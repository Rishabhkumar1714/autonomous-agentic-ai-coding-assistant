"""The tool-calling loop is tested with a scripted fake model: deterministic, no Ollama."""

import itertools
import json

import pytest
from fastapi.testclient import TestClient
from langchain_core.messages import AIMessage, ToolMessage

from app.main import create_app
from app.services import llm as llm_service
from app.services.tool_calling import run_tool_calling
from tests.helpers import upload_sample


class ScriptedLLM:
    """Stands in for ChatOllama: bind_tools() returns itself, invoke() replays a script."""

    def __init__(self, replies):
        self._replies = iter(replies)
        self.seen = []

    def bind_tools(self, tools, **kwargs):
        return self

    def invoke(self, messages):
        self.seen.append(list(messages))
        return next(self._replies)


class BrokenLLM(ScriptedLLM):
    def invoke(self, messages):
        raise RuntimeError("model crashed")


def tool_call(name, args, call_id="call-1"):
    return AIMessage(content="", tool_calls=[{"name": name, "args": args, "id": call_id}])


@pytest.fixture
def file_id():
    with TestClient(create_app()) as client:
        yield upload_sample(client)


def test_model_calls_tool_then_answers(file_id):
    llm = ScriptedLLM(
        [
            tool_call("inspect_dataset", {"file_id": file_id}),
            AIMessage(content="The dataset has 20 rows and 3 duplicates."),
        ]
    )
    result = run_tool_calling("How many duplicates?", file_id, llm=llm)

    assert result.answer == "The dataset has 20 rows and 3 duplicates."
    assert result.tool_calls == [{"name": "inspect_dataset", "args": {"file_id": file_id}}]
    assert (result.rounds, result.truncated) == (1, False)

    # the real tool result was fed back to the model on its second turn
    second_turn = llm.seen[1]
    tool_messages = [m for m in second_turn if isinstance(m, ToolMessage)]
    assert json.loads(tool_messages[0].content)["duplicate_rows"] == 3


def test_system_prompt_contains_the_file_id(file_id):
    llm = ScriptedLLM([AIMessage(content="ok")])
    run_tool_calling("hi", file_id, llm=llm)
    assert file_id in llm.seen[0][0].content


def test_answer_without_tools_is_allowed(file_id):
    result = run_tool_calling("hi", file_id, llm=ScriptedLLM([AIMessage(content="Hello")]))
    assert (result.answer, result.rounds, result.tool_calls) == ("Hello", 0, [])


def test_model_passing_wrong_file_id_gets_an_error_it_can_read(file_id):
    llm = ScriptedLLM(
        [
            tool_call("inspect_dataset", {"file_id": "0" * 32}),
            AIMessage(content="I could not find that file."),
        ]
    )
    result = run_tool_calling("q", file_id, llm=llm)
    tool_message = next(m for m in llm.seen[1] if isinstance(m, ToolMessage))
    assert "error" in json.loads(tool_message.content)
    assert result.answer == "I could not find that file."


def test_hallucinated_tool_name_does_not_crash(file_id):
    llm = ScriptedLLM([tool_call("delete_everything", {}), AIMessage(content="Sorry.")])
    result = run_tool_calling("q", file_id, llm=llm)
    tool_message = next(m for m in llm.seen[1] if isinstance(m, ToolMessage))
    assert "not a valid tool" in tool_message.content.lower()
    assert result.answer == "Sorry."


def test_infinite_tool_loop_is_bounded(file_id):
    # a real model returns a fresh message every turn, so build fresh ones here too
    endless = (
        tool_call("preview_dataset", {"file_id": file_id}, call_id=f"call-{i}")
        for i in itertools.count()
    )
    result = run_tool_calling("q", file_id, llm=ScriptedLLM(endless), max_rounds=2)
    assert result.truncated is True
    assert result.answer is None
    assert result.rounds == 2  # exactly max_rounds executed, never more
    assert len(result.tool_calls) == 2


def test_model_failure_becomes_generation_error(file_id):
    with pytest.raises(llm_service.LLMGenerationError):
        run_tool_calling("q", file_id, llm=BrokenLLM([]))


@pytest.mark.live_llm
def test_live_model_calls_inspect_tool(file_id):
    result = run_tool_calling("How many duplicate rows does this dataset have?", file_id)
    assert any(call["name"] == "inspect_dataset" for call in result.tool_calls)
    assert result.answer
