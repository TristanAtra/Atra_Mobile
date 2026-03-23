# Atra Backend

<!-- Replace <OWNER> and <REPO> with your GitHub username and repository name -->
![Backend CI](https://github.com/TristanAtra/Backend/actions/workflows/backend-ci.yml/badge.svg)

## Overview

Backend API for Atra -- a SaaS platform for technical analysis backtesting and strategy development.

| Component | Stack |
|-----------|-------|
| **Framework** | Python 3.11, FastAPI, Uvicorn |
| **Data** | Pandas, NumPy |
| **Auth & DB** | Supabase (JWT via JWKS) |
| **Monitoring** | Sentry |
| **Deployment** | Render |

## Running Tests

```bash
pip install -r requirements.txt -r requirements-dev.txt
pytest -v --cov=src --cov-report=term-missing
```

Tests run automatically on every push via GitHub Actions (see `.github/workflows/backend-ci.yml`).

## Project Structure

```
repo-root/
├── api.py                  # FastAPI application
├── src/
│   ├── core/               # Engine, indicators, P&L, simulator
│   ├── strategies/         # Signal generators (MA cross, breakout, etc.)
│   └── data_provider/      # Market data fetching
├── tests/                  # 153 automated tests
├── requirements.txt
├── requirements-dev.txt
├── runtime.txt             # Python version for Render
├── render.yaml             # Render deployment config
├── pytest.ini
└── .github/
    └── workflows/
        └── backend-ci.yml  # CI pipeline
```
