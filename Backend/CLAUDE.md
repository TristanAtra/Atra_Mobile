# Backend Conventions

This file covers Python/FastAPI backend conventions and AI feature patterns. See the root `CLAUDE.md` for project-wide rules.

## Strategy Development

All strategies live in `src/strategies/` and follow this interface:

```python
def generate_<name>_signals(df: pd.DataFrame, params: dict) -> list[dict]:
    """
    Args:
        df: DataFrame with 'open', 'high', 'low', 'close', 'volume' columns and DatetimeIndex
        params: Strategy-specific parameters dict
    Returns:
        List of signal dicts: [{'time': pd.Timestamp, 'type': 'LONG'/'SHORT', 'price': float}, ...]
    """
```

Reference implementation: `src/strategies/ma_cross.py`.

## Testing

- Tests live in `tests/` and use fixtures from `conftest.py` (`ohlcv_df`, `simple_series`).
- Snapshot tests go in `tests/snapshots/` as JSON files.
- Tests are self-contained: in-memory DataFrames, no external services.
- AI tests: mock `LLMClient` — never call real LLM APIs in CI.
- `prepare_market_context()` is a pure function — test with `ohlcv_df` fixture. Cover edge cases: short DataFrames, flat markets, missing volume.

## DataProvider

- Single entry point: `src/core/data_provider.py`.
- Normalize symbols: `AAPL` stays `AAPL`, `USDJPY` becomes `C:USDJPY`, `BRK.B` stays `BRK.B`.
- Storage: Parquet files (`historical_data/`) or Supabase (`ohlcv_bars`), controlled by `HISTORICAL_STORE_BACKEND`.

## Configuration

All settings via `config/settings.py` and `os.getenv()`. Key env vars:
- `POLYGON_API_KEY` — market data
- `SUPABASE_URL`, `SUPABASE_JWT_SECRET` — auth and database
- Never hardcode API keys, URLs, or secrets.

## File Listings

**Routers** (`src/routers/`): `market_data.py`, `backtest.py`, `indicators.py`, `levels.py`, `ai.py`, `health.py`, `user_profile.py`, `historical_params.py`

**Models** (`src/models/`): `schemas.py`, `ai_schemas.py`, `news_schemas.py`, `user_profile.py`

**Middleware** (`src/middleware/`): `auth.py` (JWT), `rate_limit.py`, `analytics.py` (request logging), `security.py` (headers)

## Logging

Use `logging.getLogger(__name__)` everywhere. Never `print()`.

---

## AI Feature Conventions

### Module Structure

```
src/core/ai/
├── llm_client.py          # LLMClient Protocol + provider implementations + factory
├── context_builder.py     # Builds structured text context from DataFrames + indicators
├── analyst.py             # Orchestrator: fetch data → build context → call LLM → return
├── executor.py            # Agent tool-calling loop (iterative LLM ↔ tool execution)
├── prompts.py             # All LLM system/user prompts
├── tools.py               # Tool definitions for the agent loop
├── question_logger.py     # Logs AI questions/answers to Supabase
├── output_validator.py    # Validates and normalises LLM output
└── telemetry.py           # AI usage metrics and tracing
```

Router: `src/routers/ai.py` (thin endpoint, no business logic).

### LLM Client Pattern

All LLM calls go through the `LLMClient` Protocol. Never import provider SDKs (e.g., `openai`) in business logic files. Only `llm_client.py` touches provider SDKs.

To add a new LLM provider:
1. Add the provider SDK to `requirements.txt`
2. Add `<PROVIDER>_API_KEY` to `config/settings.py`
3. Create a new class implementing `LLMClient` in `llm_client.py`
4. Add a case to `create_llm_client()` factory keyed by `settings.AI_PROVIDER`

### Context Builder

`prepare_market_context()` converts DataFrames into structured text for the LLM. It reuses indicator functions from `src/core/indicators.py` — never re-implement indicator math. The LLM receives structured text, not chart images (deterministic, cheaper, auditable).

### AI Configuration

- `AI_ENABLED` — feature gate (default `false`). Endpoints return 503 when disabled.
- `AI_STANDARD_MODEL` — OpenAI model for standard mode
- `AI_REASONING_MODEL` — xAI model for reasoning mode
- `OPENAI_API_KEY`, `XAI_API_KEY`, `XAI_API_BASE`
- `AI_AGENT_TIMEOUT_SECONDS` (default 180s), `AI_AGENT_REASONING_TIMEOUT_SECONDS` (default 300s)
- `AI_PROMPT_VERSION` (default `v1`), `AI_LOG_RESPONSES` (default `false`)
