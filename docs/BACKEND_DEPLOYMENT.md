# Backend deployment (Version 7 · Part 1)

## Structure
```text
backend/
  app/main.py        FastAPI app factory (entry point: app.main:app)
  app/api/           HTTP routes only (/api/v1/...)
  app/services/      backtest orchestration, alignment, market data, status
  app/domain/        portfolio_engine.py, calendar.py (XNYS), assets
  app/providers/     Yahoo Finance prices, NBU USD/UAH
  app/core/          config (env vars), error envelope
  app/policy.py      binding model parameters
  tests/             pytest suite (no live network)
  Dockerfile         production image (Render, Railway, any Docker host)
  railway.json       Railway build + health check
render.yaml          Render Blueprint (repo root, rootDir: backend)
```

## Install and run locally
```bash
cd backend
python3 -m venv .venv
.venv/bin/pip install -r requirements.lock
.venv/bin/python -m pytest -q
.venv/bin/uvicorn app.main:app --reload --port 8000
```
Health: `GET http://localhost:8000/api/v1/health`. Docs: `/docs`.

## Environment variables
| Variable | Default | Production |
| --- | --- | --- |
| `APP_ENV` | `development` | `production` (set by the Dockerfile) |
| `FRONTEND_ORIGINS` | `http://localhost:8080` | **Required.** Comma-separated exact https origins of the frontend, e.g. `https://<app>.lovable.app`. `*`, `http://` and an empty value stop startup. |
| `PORT` | `8000` | Injected by Render/Railway |
| `DEMO_MODE` | `true` | `false` |
| `MARKET_DATA_PROVIDER` | `yahoo_finance` | `yahoo_finance` |
| `NBU_ENABLED` | `true` | `true` |
| `YAHOO_CHART_URL`, `NBU_EXCHANGE_URL` | official https URLs | keep defaults |
| `PROVIDER_TIMEOUT_SECONDS` | `10` | 1–60 |
| `CACHE_ENABLED`, `CACHE_TTL_SECONDS`, `CACHE_DIR` | on, 86400, `backend/data/cache` | cache is ephemeral on both hosts; it is rebuilt on demand |
| `MAX_HISTORY_DAYS` | `7320` | |

No API keys or secrets are needed.

## Render
1. Push the repository to GitHub.
2. Render → New → Blueprint → select the repository; `render.yaml` is detected.
3. Enter `FRONTEND_ORIGINS` when asked (your published frontend URL, plus the preview URL if wanted).
4. After deploy, open `https://<service>.onrender.com/api/v1/health`.
Free instances sleep when idle; the first request after a pause can take ~1 minute.

## Railway
1. New Project → Deploy from GitHub repo.
2. Service Settings → Root Directory: `backend` (uses `Dockerfile` and `railway.json`).
3. Variables: `FRONTEND_ORIGINS=https://<app>.lovable.app`, `DEMO_MODE=false`.
4. Settings → Networking → Generate Domain, then open `/api/v1/health`.

## Connecting the frontend (next stage)
Set `VITE_API_BASE_URL` to the backend base URL **without** `/api/v1`, e.g. `https://<service>.onrender.com`, and rebuild/publish the frontend. The value is public (bundled into the browser). The header indicator turns to "connected" only after a valid `/api/v1/health` response.


## Transfer verification (2026-12-08)
The target keeps TanStack Start hosting and the original external Python engine. The Python service must be redeployed with the additive `/portfolio/compare`, `/portfolio/scenario`, and `/portfolio/tax-estimate` endpoints before these pages work in production.

The preview's origin is already included in `render.yaml`. Add the final published origin to `FRONTEND_ORIGINS` after publication. No secrets are required for Yahoo Finance or NBU. The service remains a public computational API; production operators should apply rate limiting and capacity monitoring appropriate to its Monte Carlo workload.

The Data & Settings page can connect to an HTTPS service for the current browser session. For persistent configuration, set the public `VITE_API_BASE_URL` during deployment; the local verification service is not a production URL and is not bundled into the frontend.

Original `requirements.lock` is preserved. Tests used Python 3.13 and the versions listed in `requirements.verified.txt`; exact source-lock installation and the production Docker image were not independently verified.
