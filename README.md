# Autonomous Agentic AI Coding Assistant

> Work in progress: built incrementally in 12 phases. Current status: **Phase 3 (dataset inspection and tool calling)**.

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
| 2 | Ollama connection, safe CSV/XLSX upload, structured errors | done |
| 3 | Synthetic sales dataset, dataset inspection, LangChain tools + ToolNode loop | done |
| 4-12 | Agent graph, codegen, sandbox, validation, UI, docs, publishing | planned |

## API (so far)

| Method | Path | Purpose |
|--------|------|---------|
| GET | `/health` | Service status |
| GET | `/llm/ping[?generate=true]` | Checks Ollama and the configured model |
| POST | `/upload` | Upload a `.csv` or `.xlsx` file, returns a `file_id` |
| GET | `/datasets/{file_id}/inspect` | Deterministic profile: shape, types, missing values, duplicates, warnings |
| POST | `/datasets/{file_id}/ask` | Ask a question; the model calls inspection tools (bounded loop) |

All errors share one shape: `{"error": {"code": "...", "message": "..."}}`.

## Using Ollama

```powershell
ollama pull llama3.1:8b        # or: ollama pull llama3.2:3b  (lighter, then set OLLAMA_MODEL in .env)
ollama run llama3.1:8b "hi"    # quick manual test
```

## Demo dataset

`sample_data/sales_raw.csv` is fully synthetic: 20 rows with 3 duplicates, 2 missing quantities,
text prices like `$45.00` and mixed date formats. `sample_data/sales_expected.json` holds the
expected cleaned results (15 rows, total revenue 11,460.00, top product Phone), which tests
verify against an independent reference implementation.
