# Autonomous Agentic AI Coding Assistant

> Work in progress: built incrementally in 12 phases. Current status: **Phase 1 (project foundation)**.

An autonomous agent that understands a natural-language data task, inspects an uploaded dataset,
generates Python code, runs it in an isolated sandbox, fixes its own errors, independently
validates the result, and delivers a downloadable report.

![Architecture](docs/architecture.png)

## Quick start (Windows PowerShell)

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
copy .env.example .env
pytest
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/health (or http://127.0.0.1:8000/docs).

## Status

| Phase | Scope | State |
|-------|-------|-------|
| 1 | Environment + project structure | done |
| 2-12 | LLM, agent graph, sandbox, validation, UI, docs, publishing | planned |
