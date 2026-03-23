# Atra AI Development Plan

## Vision

Evolve Atra from a manual backtesting tool into an AI-driven trading analysis platform. LLMs act as an intelligent layer on top of existing infrastructure — reading market data, interpreting indicators, configuring strategies, and generating analysis reports.

## Architecture Decisions (Locked — Do Not Re-Debate)

- **LLM abstraction**: All LLM calls go through `LLMClient` Protocol in `src/core/ai/llm_client.py`. Never import provider SDKs in business logic.
- **Structured text, not vision**: `prepare_market_context()` computes indicators and serializes to text. The LLM never sees chart images.
- **Strategy via JSON**: LLM outputs `MultiIndicatorBacktestParams`-compatible JSON to configure backtests. No code generation.
- **Feature gate**: `AI_ENABLED` env var (default `false`). Endpoint returns 503 when disabled.
- **Starting model**: OpenAI `gpt-4o-mini`. Multi-provider support via factory pattern.
- **Conventions**: See `.cursor/rules/ai-feature.mdc` for full coding patterns.

## Phase Overview

| Phase | Description | Status |
|-------|-------------|--------|
| 1 | AI Chart Analyst — read-only `POST /ai/analyze` endpoint | IN PROGRESS |
| 2 | Strategy Suggestion — LLM configures and runs backtest | NOT STARTED |
| 3 | News Integration — Polygon.io News API + sentiment | NOT STARTED |
| 4 | Full Report Generation — combined analysis + backtest + news | NOT STARTED |
| 5 | Frontend AI Panel — UI for triggering and displaying analysis | NOT STARTED |

---

## Phase 1: AI Chart Analyst

### Completed

- [x] **Step 0**: Cursor rules — created `.cursor/rules/ai-feature.mdc`, updated `project-overview.mdc` and `architecture.mdc` with AI layer
- [x] **Step 1**: Dependencies + config — added `openai>=1.0.0` to `requirements.txt`, added `AI_ENABLED`, `AI_MODEL`, `OPENAI_API_KEY` to `config/settings.py`

### Next Steps

- [x] **Step 2**: Create `src/core/ai/llm_client.py` — `LLMClient` Protocol + `OpenAIClient` + `create_llm_client()` factory
- [x] **Step 3**: Create `src/core/ai/context_builder.py` — `prepare_market_context(df, symbol, timeframe)` using existing indicator functions
- [x] **Step 4**: Create `src/core/ai/analyst.py` — `analyze_chart()` orchestrator + `SYSTEM_PROMPT`
- [x] **Step 5**: Create `src/routers/ai.py` — `POST /ai/analyze` endpoint with `AnalyzeChartRequest`/`AnalyzeChartResponse` models
- [x] **Step 6**: Register router in `api.py` — 2 lines (import + `app.include_router`)
- [x] **Step 7**: Write `tests/test_ai_analyst.py` — 10 test cases covering context_builder, llm_client, analyst
- [ ] **Step 8**: Manual verification with real API key

### File Inventory

| File | Status | Step | Notes |
|------|--------|------|-------|
| `.cursor/rules/ai-feature.mdc` | Created | 0 | AI coding conventions |
| `.cursor/rules/project-overview.mdc` | Modified | 0 | Added AI to Tech Stack + Layout |
| `.cursor/rules/architecture.mdc` | Modified | 0 | Added AI to code ownership, deps, routers |
| `Backend/requirements.txt` | Modified | 1 | Added `openai>=1.0.0` |
| `Backend/config/settings.py` | Modified | 1 | Added AI_ENABLED, AI_MODEL, OPENAI_API_KEY |
| `Backend/src/core/ai/__init__.py` | Created | 2 | Empty package init |
| `Backend/src/core/ai/llm_client.py` | Created | 2 | LLMClient Protocol + OpenAI impl + factory |
| `Backend/src/core/ai/context_builder.py` | Created | 3 | Market context builder |
| `Backend/src/core/ai/analyst.py` | Created | 4 | Orchestrator |
| `Backend/src/routers/ai.py` | Created | 5 | Thin router |
| `Backend/api.py` | Modified | 6 | Added ai_router import + include |
| `Backend/tests/test_ai_analyst.py` | Created | 7 | 10 tests (context_builder, llm_client, analyst) |

---

## Agent Instructions

1. Read this file to understand current progress before starting work.
2. Pick up from the first unchecked step.
3. Follow conventions in `.cursor/rules/ai-feature.mdc`.
4. Run `ruff check .` and `pytest -v --tb=short` from `Backend/` after every Python change.
5. After completing a step, update this file: check off the step, update file inventory status, and note any deviations.
