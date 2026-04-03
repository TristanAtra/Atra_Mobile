# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Project Overview

Atra is an AI-driven trading analysis SaaS platform. It provides market data visualization, technical indicator analysis, strategy backtesting, and AI-powered chart analysis. The codebase is a monorepo with a Python/FastAPI backend and a React/TypeScript frontend.

## Repository Layout

```
Atra_SaaS_v1/
├── Backend/          # FastAPI API server (Python 3.11)
│   ├── api.py        # Entry point — middleware stack + router mounting only, no endpoints
│   ├── config/       # settings.py — all config via os.getenv()
│   ├── src/
│   │   ├── routers/  # Endpoint handlers (thin: validate → call core → return)
│   │   ├── core/     # Business logic, data access, indicators, backtesting
│   │   │   └── ai/   # LLM abstraction, context builder, analyst orchestrator, agent tools
│   │   ├── strategies/  # Signal generation (ma_cross, breakout, multi_indicator, etc.)
│   │   ├── models/   # Pydantic schemas
│   │   └── middleware/  # Auth (Supabase JWT), rate limiting, analytics, security headers
│   ├── migrations/   # SQL migrations (run manually in Supabase Dashboard)
│   ├── scripts/      # Backfill, eval, data sanity checks
│   └── tests/        # pytest tests with deterministic fixtures
└── Frontend/trade-compass/  # React 18 + TypeScript + Vite
    └── src/
        ├── components/trading/  # TradingChart, AIChat, StrategyLab, IndicatorPanel
        ├── pages/       # Landing, Login, SignUp, Index (main dashboard)
        ├── hooks/       # useMarketDataPaginated, useIndicators, useAIConversation, etc.
        ├── types/       # TypeScript type definitions
        ├── lib/         # authFetch, supabase client, chart utilities
        └── config/      # API config, feature flags
```

## Common Commands

### Backend (run from `Backend/`)

```bash
# Run dev server
uvicorn api:app --reload --host 0.0.0.0 --port 8000

# Lint
ruff check .

# Format
ruff format .

# Run all tests
pytest -v --tb=short

# Run a single test file
pytest tests/test_engine.py -v --tb=short

# Run a specific test
pytest tests/test_engine.py::test_function_name -v

# Run tests with coverage
pytest -v --cov=src --cov-report=term-missing

# Install dependencies
pip install -r requirements.txt -r requirements-dev.txt
```

### Frontend (run from `Frontend/trade-compass/`)

```bash
npm run dev        # Dev server on port 8080
npm run build      # Production build
npm run lint       # ESLint
npm run test       # Vitest unit tests
npm run test:watch # Watch mode
npm run format     # Prettier
npm run e2e        # Playwright e2e tests
```

## Architecture Rules

**Dependency flow is strictly downward:** `api.py/routers → core/strategies → data_provider → store → config`

- **api.py** is ~150 lines: middleware stack + router mounting. Never add endpoints or business logic here.
- **New endpoints** go in `src/routers/<domain>.py`, registered via `app.include_router()` in api.py.
- **All OHLCV data** flows through `DataProvider` (`src/core/data_provider.py`). Never call Polygon.io API or stores directly.
- **AI/LLM calls** go through `LLMClient` protocol in `src/core/ai/llm_client.py`. Never import provider SDKs in business logic.
- **Configuration** lives in `config/settings.py` via `os.getenv()`. Never hardcode values.
- **Strategies** follow `generate_<name>_signals(df, params) -> list[dict]` interface (see `ma_cross.py`).

## Key Architectural Patterns

- **Store abstraction**: `HISTORICAL_STORE_BACKEND` env var switches between Parquet files (`historical_data/`) and Supabase (`ohlcv_bars` table).
- **Stale-first**: When `HISTORICAL_STALE_FIRST_ENABLED=true`, DataProvider serves cached data immediately and refreshes the tail in background.
- **AI feature gate**: `AI_ENABLED` env var (default false). AI endpoints return 503 when disabled.
- **LLM multi-provider**: OpenAI (`AI_STANDARD_MODEL`) for standard analysis, xAI/Grok (`AI_REASONING_MODEL`) for reasoning mode. Factory pattern in `llm_client.py`.
- **Auth**: Supabase JWT validation (HS256 or ES256 via JWKS). Middleware skips health/docs paths.
- **Analytics middleware**: Logs requests to Supabase `api_request_log` table.

## Code Style

### Backend (Python 3.11)
- Linter/formatter: Ruff (`ruff.toml`). Target Python 3.11, line length 120.
- Pre-commit hooks: trailing whitespace, EOF fixer, ruff check, ruff format.
- Logging: `logging.getLogger(__name__)` everywhere.
- Tests: deterministic in-memory DataFrames from `conftest.py` fixtures (`ohlcv_df`, `simple_series`). No external service calls.

### Frontend (TypeScript)
- Build: Vite with React SWC plugin. Path alias `@` → `./src`.
- UI: shadcn/ui (Radix) + Tailwind CSS. Custom theme with HSL variables for chart/trading colors.
- Data fetching: TanStack React Query. Auth: Supabase JS client.
- Charting: Lightweight Charts (trading) + Recharts (general).
- Forms: React Hook Form + Zod validation.

## Data Flow

**Market data request:**
Request → Auth middleware (JWT) → Router → DataProvider → Store (file/Supabase) or Polygon.io API → Response

**AI analysis:**
`POST /ai/analyze` → Router → `analyst.py` orchestrator → DataProvider (data) + NewsProvider (news) → `context_builder.py` → `llm_client.py` (LLM call) → `question_logger.py` (log to Supabase) → Response

## Migrations

SQL files in `Backend/migrations/` (001–007). Run manually via Supabase Dashboard SQL Editor or `supabase db push`. They are numbered and sequential.

## Do Not Break Existing Code

- Never delete, modify, refactor, or rename code unrelated to the current task.
- Never remove existing imports, functions, endpoints, or parameters.
- When adding new code, append — do not rewrite surrounding functions.
- For multi-file changes: state which files you will modify first, make changes one file at a time, and run tests after each file.

## Where Code Belongs

| Code type | Location |
|-----------|----------|
| New API endpoint | `src/routers/<domain>.py` (never `api.py`) |
| Business logic | `src/core/` or `src/strategies/` |
| Data access (OHLCV) | Through `DataProvider` only |
| Pydantic models | `src/models/` or same file as router |
| AI/LLM logic | `src/core/ai/` |
| Shared utilities | `src/core/` |
| Config | `config/settings.py` via `os.getenv()` |

## API Status Codes

- `400` — bad input (missing params, invalid values)
- `404` — resource not found (no data for symbol)
- `500` — unexpected server error (always log with `logger.exception()`)
- `202` — long-running operations, return job ID for polling
- Non-OHLCV Supabase calls (analytics, AI logging, user profiles) create their own client in the module that needs it.

## Code Quality

- Python: type hints required on all new/modified function signatures.
- Python: no bare `except Exception` — catch specific types; use `logger.exception()` only at top-level boundaries.
- Python: Pydantic models for all new endpoints with `Field()` validation. No file over 500 lines.
- TypeScript: no `any` — use `unknown` + narrowing or define a proper interface.
- Both: log messages must include context (operation, symbol, user, endpoint).

## Quality Checks (run after every change)

- After Python changes: `ruff check .` (zero errors required) then `pytest -v --tb=short` (all pass). Auto-fix: `ruff check . --fix`.
- After TypeScript changes: `npm run format:check` from `Frontend/trade-compass/`. Auto-fix: `npm run format`.
- Task is not complete until lint + tests pass. New features must include tests.

## Git Workflow

- Create a feature branch before making changes (`feature/description` or `fix/description`).
- Commit messages describe the "why", not the "what".
- Never commit `.env` files, API keys, or secrets.

## Accessibility

- All interactive elements must be keyboard-navigable.
- Use semantic HTML (`<button>`, `<nav>`, `<main>`) over generic `<div>` with click handlers.
- Add ARIA labels to icon-only buttons and non-text controls.
- Color must not be the sole indicator of state — use icons or text too.

## Performance

- API endpoints must respond in <500ms for cached data, <2s for uncached.
- Frontend: lazy-load heavy components (TradingChart, StrategyLab) with `React.lazy()`.
- Do not add npm packages >50KB gzipped without discussing alternatives first.

## Error Handling (User-Facing)

- Every page must be wrapped in an error boundary.
- User-facing errors must show a friendly message, never a stack trace.
- Network errors should show retry options, not crash the UI.

## Frontend File Size

- React components over 300 lines should be split into smaller sub-components.
- Hooks over 200 lines should be split by concern.

## Keeping Rules Current

- When your task creates new directories, moves files, adds new providers/integrations, or removes major components, update the relevant `CLAUDE.md` file to reflect the change.
