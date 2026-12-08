# Version 4 — backend foundation and API integration

## Backend layout (`backend/app/`)

| Folder | Holds |
|---|---|
| `api/` | `deps.py` (settings dependency), `v1/routes.py` (HTTP layer only) |
| `core/` | `config.py` (env settings, versions), `errors.py` (central exception handlers) |
| `domain/` | `assets.py` (asset catalog data); binding model rules stay in `app/policy.py` |
| `providers/` | `base.py`: provider interfaces + registry, all `not_implemented` |
| `schemas/` | Pydantic response models and the error envelope |
| `services/` | `asset_catalog.py`, `system_status.py` |
| `utils/` | `request_id.py` (X-Request-ID middleware) |
| `backend/data/cache/` | reserved for a future Parquet cache (git-ignored) |
| `backend/tests/` | `test_foundation.py` (policy), `test_api.py`, `test_config.py` |

## Endpoints

- `GET /api/v1/health` — `{status, backend, api_version, app_version, stage, financial_engine}`
- `GET /api/v1/system/status` — backend, versions, environment, `demo_mode`, market-data status/providers, per-service availability. Only `health` and `asset_catalog` are `available`.
- `GET /api/v1/assets` — SPY, QQQ, GLD, TLT, BTC-USD with symbol, name, asset_class, currency, provider_id, provider_symbol, availability (`catalog_only`).
- `GET /api/v1/assets/{symbol}` — single asset; 404 / 422 use the error envelope.

Errors: `{"error": {"code", "message", "request_id", "details"}}`; 500s never include internals. OpenAPI at `/docs`.

## Configuration

Backend: `APP_ENV`, `FRONTEND_ORIGINS` (exact allowlist, `*` rejected), `DEMO_MODE`, `MARKET_DATA_PROVIDER` (placeholder). Frontend: `VITE_API_BASE_URL`. See the two `.env.example` files.

## Preserved model parameters (not implemented)

`app/policy.py`: UAH capital input, NBU rates, monthly rebalancing at the close of the first NYSE trading day, zero commissions, 23% hypothetical tax, 252-day horizon, 1,000 simulations, Cholesky correlation, 95% VaR/CVaR.

## Limitations

- The Lovable preview runs over HTTPS and cannot reach a backend on `localhost`; a deployed HTTPS backend URL is needed for the preview to show "підключено".
- Python dependencies are not version-locked yet.
