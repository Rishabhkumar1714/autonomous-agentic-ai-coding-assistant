"""A small, bounded tool-calling loop built with LangGraph.

    START -> model --(wants tools)--> tools -> model -> ... -> END

* ``llm.bind_tools`` tells the model which tools exist.
* ``ToolNode`` executes whatever tool calls the model asked for.
* ``tools_condition`` is the conditional edge: tool calls -> "tools", otherwise END.
* The loop is bounded by a recursion limit, so a confused model cannot run forever.
"""

import logging
from dataclasses import dataclass, field
from typing import Any

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.errors import GraphRecursionError
from langgraph.graph import START, MessagesState, StateGraph
from langgraph.prebuilt import ToolNode, tools_condition

from app.services.llm import LLMGenerationError, get_llm
from app.tools import DATASET_TOOLS

logger = logging.getLogger(__name__)

SYSTEM_PROMPT = (
    "You are a careful data analyst assistant. The user uploaded a dataset with "
    "file_id '{file_id}'. Always call the provided tools to look at the data before "
    "answering, passing exactly this file_id. Never guess column names, types or counts. "
    "Answer briefly, using only what the tools returned."
)


@dataclass
class ToolCallingResult:
    answer: str | None
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    rounds: int = 0
    truncated: bool = False


def build_graph(llm: Any):
    model = llm.bind_tools(DATASET_TOOLS)

    def call_model(state: MessagesState) -> dict[str, list[Any]]:
        return {"messages": [model.invoke(state["messages"])]}

    graph = StateGraph(MessagesState)
    graph.add_node("model", call_model)
    graph.add_node("tools", ToolNode(DATASET_TOOLS))
    graph.add_edge(START, "model")
    graph.add_conditional_edges("model", tools_condition)
    graph.add_edge("tools", "model")
    return graph.compile()


def run_tool_calling(
    question: str, file_id: str, llm: Any | None = None, max_rounds: int = 3
) -> ToolCallingResult:
    """Ask a question about an uploaded dataset, letting the model call tools (bounded)."""
    graph = build_graph(llm or get_llm())
    messages = [
        SystemMessage(content=SYSTEM_PROMPT.format(file_id=file_id)),
        HumanMessage(content=question),
    ]

    last_state: dict[str, Any] = {"messages": messages}
    truncated = False
    try:
        for state in graph.stream(
            {"messages": messages},
            config={"recursion_limit": 2 * max_rounds + 1},
            stream_mode="values",
        ):
            last_state = state
    except GraphRecursionError:
        truncated = True
    except Exception as exc:
        logger.exception("Tool-calling run failed")
        raise LLMGenerationError("The model did not complete the request.") from exc

    history = last_state["messages"]
    ai_messages = [m for m in history if isinstance(m, AIMessage)]
    # Only count tool calls that were actually executed (a result came back for them).
    executed_ids = {m.tool_call_id for m in history if isinstance(m, ToolMessage)}
    executed = [
        [call for call in m.tool_calls if call["id"] in executed_ids] for m in ai_messages
    ]
    calls = [{"name": call["name"], "args": call["args"]} for group in executed for call in group]
    rounds = sum(1 for group in executed if group)

    final = ai_messages[-1] if ai_messages else None
    answer = None
    if final is not None and not final.tool_calls and not truncated:
        answer = str(final.content).strip() or None
    return ToolCallingResult(answer=answer, tool_calls=calls, rounds=rounds, truncated=truncated)
