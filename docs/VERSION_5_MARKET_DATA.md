# Version 5 — real market data and NBU exchange rates

Source data only: retrieve, validate, normalize, cache and expose. No returns, backtesting,
rebalancing, tax, conversion, Monte Carlo or risk metrics.

## Provider architecture

```text
api/v1/routes.py ──> services/market_data.py ──> utils/file_cache.py (JSON files)
                          │                 └──> services/provider_health.py (last real outcome)
                          ├──> providers/yahoo.py  (PriceHistoryProvider)
                          └──> providers/nbu.py    (ExchangeRateProvider)
                                 └── services/data_quality.py (sort, de-duplicate)
```

Contracts live in `providers/base.py`. The asset catalog (`domain/assets.py`) decides which
provider and provider symbol serve an asset, so new assets are a catalog change.

## Yahoo Finance

- Uses the public chart API (`/v8/finance/chart/{symbol}`, `interval=1d`, adjusted close
  included) over `httpx`, which was already a dependency.
- **Discrepancy with earlier docs:** the architecture named `yfinance`. It was declared but
  never used; it wraps the same endpoint and pulls heavy dependencies, so it was removed from
  `pyproject.toml`. No new dependency was added.
- Trading date = the bar's timestamp in the exchange's own timezone (`exchangeTimezoneName`),
  so NYSE bars keep their US date and BTC-USD keeps its UTC date.
- `period2` is exclusive, so the request asks for `end_date + 1 day`, then drops anything
  outside the requested range.
- Raw OHLC and `adjusted_close` are kept separately. Adjusted close is for total-return
  analysis only; it is not an executable price. Prices are passed through unrounded
  (Yahoo returns float32-like values such as `472.1600036621094`).
- Only USD-quoted series are accepted.

## NBU

- Official range endpoint `https://bank.gov.ua/NBU_Exchange/exchange_site?start=YYYYMMDD&end=YYYYMMDD&valcode=usd&json`
  (configurable via `NBU_EXCHANGE_URL`, https only). `rate_per_unit` is used, or `rate / units`.
- `date` is the published `exchangedate`, unchanged. Observed in real data: NBU publishes
  entries for weekends and holidays (carrying the previous official rate). They are returned
  as published; dates NBU does not publish stay absent. No forward fill, no unofficial fallback.

## Endpoints

`GET /api/v1/market-data/history?symbol=SPY&start_date=2024-01-01&end_date=2024-01-05`
(real response, observations shortened):

```json
{"schema_version":"1","symbol":"SPY","asset":{"symbol":"SPY","name":"SPDR S&P 500 ETF Trust","asset_class":"equity_etf","currency":"USD","provider_id":"yahoo_finance","provider_symbol":"SPY","availability":"catalog_only"},
 "provider":"yahoo_finance","requested_range":{"start_date":"2024-01-01","end_date":"2024-01-05"},
 "actual_range":{"start_date":"2024-01-02","end_date":"2024-01-05"},"observation_count":4,
 "data_status":"complete","warnings":[],"retrieved_at":"…","cache":{"hit":false,"cached_at":"…"},
 "observations":[{"symbol":"SPY","date":"2024-01-02","open":472.16,"high":473.67,"low":470.49,"close":472.65,"adjusted_close":457.67,"volume":123623700,"currency":"USD","provider":"yahoo_finance","retrieved_at":"…"}]}
```

`GET /api/v1/exchange-rates/history?currency=USD&start_date=2024-01-05&end_date=2024-01-08`:

```json
{"schema_version":"1","currency":"USD","base_currency":"UAH","source":"nbu",
 "requested_range":{"start_date":"2024-01-05","end_date":"2024-01-08"},
 "actual_range":{"start_date":"2024-01-05","end_date":"2024-01-08"},"observation_count":4,
 "data_status":"complete","warnings":[],"retrieved_at":"…","cache":{"hit":false,"cached_at":"…"},
 "observations":[{"date":"2024-01-05","currency_code":"USD","rate":38.0412,"source":"nbu","retrieved_at":"…"}]}
```

`data_status` is `partial` whenever `warnings` is non-empty.

## Errors (central envelope)

| Status | code | When |
|---|---|---|
| 422 | `validation_error` | bad date format / parameter shape |
| 422 | `invalid_date_range` | start after end, or end in the future |
| 422 | `date_range_too_large` | span > `MAX_HISTORY_DAYS` |
| 422 | `unsupported_symbol` / `unsupported_currency` | not in catalog / not USD |
| 404 | `no_data` | provider answered with no usable observations (e.g. a weekend-only SPY range) |
| 502 | `provider_http_error`, `provider_unreachable`, `provider_malformed_response`, `provider_unexpected_currency`, `provider_conflicting_data` | upstream failure |
| 503 | `provider_not_configured` | provider disabled by config |
| 504 | `provider_timeout` | upstream too slow |

## Data quality rules

- Sorted chronologically; identical duplicate dates collapse with a `duplicate_date` warning;
  conflicting duplicates fail the request (502).
- Rows with any missing OHLC value are excluded (`incomplete_observation`), never filled.
- Rows with non-positive, non-finite or inconsistent prices (high < low, open/close outside
  the range) are excluded (`invalid_observation`). Invalid adjusted close becomes `null`.
- No weekend/holiday prices are created. There is no exchange calendar yet, so calendar gaps
  are not listed; they are simply absent and must never be treated as zero returns.
- Past-only: `end_date` cannot be in the future. Cross-asset and NBU business-day alignment
  is deferred to a separate service in a later phase.

## Cache

- One JSON file per (kind, provider, symbol/currency, start, end) in `backend/data/cache/`
  (git-ignored). Each file stores its identity; a mismatch, parse error or bad payload deletes
  the file and refetches. Writes are atomic; write failures never fail the request.
- Expiry: a single TTL, `CACHE_TTL_SECONDS` (default 24 h); `0` or `CACHE_ENABLED=false`
  disables it. Empty and failed responses are never cached.

## System status

Providers report `implemented`, `configured` and `availability`. Availability comes only
from the last real provider request (`unknown` before any), so status checks make no
external calls. Configuration values are never returned.

## Dependencies and testing

- `pyproject.toml` ranges, plus `backend/requirements.lock` with exact versions verified on
  Python 3.11.18.
- `cd backend && pip install -e '.[test]' && pytest` — all provider tests use
  `httpx.MockTransport`; no network needed.

## Known limitations

- Yahoo's chart API is unofficial and undocumented; usage terms and availability are not guaranteed.
- No exchange calendar, so missing trading days are not reported as gaps.
- Cache TTL is uniform: an old, closed range still expires after the TTL.
- The frontend has typed client methods and state mapping but no UI uses real data yet.
