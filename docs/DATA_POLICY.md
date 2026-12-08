# Market data policy — stage 0.2

## 1. Scope and source review

This is a future backend specification, not an implemented integration. Reviewed the archived project's `AGENTS.md` and lowercase `docs/architecture.md`; `docs/PROJECT_SPEC.md` and uppercase `docs/ARCHITECTURE.md` are not present. The external Python provider boundary and TanStack frontend boundary remain unchanged. No network requests, cache storage, schemas, frontend features or fake results are introduced.

The Python backend owns provider access, normalization, time-series alignment, caching and diagnostics. The frontend only displays backend-provided values, timestamps and quality status. Financial conventions are defined in [FINANCIAL_MODEL.md](FINANCIAL_MODEL.md).

## 2. Historical asset prices: Yahoo Finance via yfinance

Initial symbols: SPY, QQQ, GLD, TLT and BTC-USD. Request historical data using yfinance with an **explicitly configured adjusted-price mode**, never a library default assumed stable across versions. Verify and record the chosen mode, returned columns, adjustment semantics and library version before implementation. Normalize provider responses, including variable column layouts, into consistent positive daily USD price series.

Use adjusted historical closing prices where supported. If required adjusted prices are unavailable or provider semantics are uncertain, emit a diagnostic rather than silently mixing adjusted and unadjusted series. Preserve adjustment provenance. Do not separately add dividends/splits already represented by adjusted prices. The engine's adjusted-price units are modeling units, not necessarily executable brokerage holdings.

Do not assume every asset uses the same calendar or timezone. Do not treat a daily label as proof that its candle is complete. Verify daily-candle boundaries and provider timezone metadata, particularly for BTC-USD, against the UTC convention below.

Yahoo Finance/yfinance availability, completeness, usage rights and service behavior must be verified before production; this policy makes no guarantee of an SLA, real-time entitlement or permission to redistribute data. Provider errors must never lead to fabricated observations or silent substitution of another source.

## 3. Official NBU USD/UAH rates

Source endpoint:

`https://bank.gov.ua/NBUStatService/v1/statdirectory/exchange`

Request official historical USD observations using supported date/currency parameters verified during integration. Validate the returned currency and effective date; do not mistake the date retrieved for the date effective. The numeric rate is **UAH per one USD**, not its reciprocal.

Retain separately:

- Official effective exchange-rate date.
- Actual publication/availability timestamp, only if supplied or otherwise reliably verified.
- UTC retrieval timestamp.
- Source and request coverage.
- Raw-response provenance sufficient to audit normalization without storing secrets.

For valuation date \(t\), use an official rate effective on \(t\), or the latest previously available official rate with effective date \(\leq t\). If exact publication timestamps are known, require availability no later than the valuation cutoff too. Never use a future-effective rate, backward-fill from a later observation, or silently substitute an unofficial source.

If publication-time metadata is unavailable, explicitly label `publication_time_unknown` and apply the effective-date/end-of-UTC-day information convention. Historical retrieval after the modeled day does not prove publication before that day's cutoff. Do not invent publication timestamps or claim a fully point-in-time intraday backtest. This limitation must accompany results using that convention; stricter point-in-time eligibility would require an independently verified publication archive.

## 4. Calendar, valuation cutoff and completion

Use the **XNYS** exchange-session calendar as the primary historical and future portfolio valuation grid. A maintained calendar library must be selected/versioned during implementation; use its actual holidays, exceptional closures, daylight-saving rules and early closes, not weekday filtering or a hardcoded 252-day calendar.

For XNYS session date \(t\), the daily information cutoff is the end of the corresponding UTC calendar day. An equivalent precise representation is the next UTC midnight as an exclusive interval boundary; accept only observations completed within the day. Record both session date and cutoff semantics, avoiding ambiguous local-midnight conversions.

| Factor | Observation for XNYS valuation date \(t\) | Completion rule |
| --- | --- | --- |
| US-listed assets | Corresponding XNYS session adjusted closing price | Session has closed; the observation represents that completed session |
| BTC-USD | Daily UTC candle covering date \(t\) | Candle interval \([t\ 00{:}00\ UTC,(t+1)\ 00{:}00\ UTC)\) has fully completed |
| USD/UAH | Official rate effective on \(t\), otherwise eligible prior rate | Effective date is no later than \(t\); apply known publication cutoff or label its absence |

Normalize timestamps as timezone-aware UTC, while preserving original provider timezone and effective/session labels. Distinguish a date label from a timestamp. ETF session labels must map through XNYS; BTC labels must map to the correct UTC candle. Do not shift labels blindly through UTC conversion.

Because the BTC candle completes at the following midnight, a valuation for \(t\) cannot be considered complete before that boundary when BTC is selected. Even without BTC, the prescribed daily cutoff remains end-of-UTC-day. This is a daily analytical information convention, not an assertion that all assets can be traded simultaneously at that cutoff. The specified close-based rebalance is an idealized frictionless allocation calculation.

Exclude current or future incomplete sessions/candles. Report the latest completed eligible valuation date, not merely the requested end date or provider's newest row. Forecast dates are future XNYS sessions, not generic weekdays.

## 5. Synchronization and look-ahead prevention

Required normalization sequence for a future implementation:

1. Validate input range, selected symbols and provider responses.
2. Generate the XNYS session grid for the requested period; identify scheduled monthly rebalance sessions independently of data availability.
3. Map completed ETF session closes and completed BTC daily UTC candles to that grid.
4. Load enough prior official FX history to determine an eligible rate at the first valuation. Keep any lookback retrieval separate from the requested reporting period; do not invent a maximum carry age.
5. Align NBU rates through a past-only as-of join using eligible effective dates and known availability where available.
6. Mark invalid/missing observations and carried FX with provenance.
7. Select the first fully eligible valuation session; report actual versus requested dates.
8. Validate continuity through the end of the requested completed interval before producing a complete backtest or calibration matrix.

**Never backward-fill, interpolate using later observations, use future prices/rates, or incorporate unfinished candles.** Cache retrieval must also apply these cutoffs; having a future observation on disk does not make it eligible in a historical calculation.

The next portfolio-session return may span a weekend or exchange holiday legitimately. For instance, Friday-to-Monday BTC return includes the weekend and is one synchronized XNYS-to-XNYS return. Conversely, an unexplained missing XNYS session must not be silently dropped so a multiday return is mislabeled as a single-session return.

For calibration, compute all selected asset and FX log returns on the same consecutive eligible session pairs. Require at least 60 complete return rows and prefer at least 252. A copied FX rate can legitimately create a zero FX return; do not confuse that with an invented ETF price. Report the accepted calibration range, sample count and all rejected/missing dates.

## 6. Missing observations and carried FX

### ETFs

- No valuation row on a normal exchange holiday; this is not missing market data.
- An absent ETF close on a scheduled XNYS session is an unexplained data-quality problem until investigated.
- Never silently forward-fill, backward-fill, replace with zero, use another session's close, or shift rebalancing.

### Cryptocurrency

- BTC trades 24/7 but portfolio valuations still follow XNYS sessions.
- Weekend candles need not become standalone valuation rows.
- A missing or unfinished UTC candle on a required valuation date is a diagnostic; a previous candle is not an automatic substitute.

### FX

- Past-only carry-forward of the latest eligible official rate is allowed when no new observation exists for the valuation date.
- Preserve its actual effective date, whether it was carried and its age. A carried rate is not a newly published rate.
- Absence of any eligible prior official rate blocks valuation.
- An unexpected gap or provider outage must remain visible even if an eligible carried rate permits calculation; normal publication schedules and unexplained gaps must be distinguishable where provider metadata permits.
- Maximum acceptable carry age, if required operationally, needs an explicit approved policy; no silent expiry or fabricated rule is introduced here.

Initial missing-data sessions may be skipped only to locate the first eligible construction date, with diagnostics. Missing required observations after construction block a **complete** backtest by default; no undocumented partial-series accounting, deferred rebalance or gap bridging is permitted. Any future partial-results mode must define completeness and accounting behavior first.

## 7. Cache design and reliability

Historical datasets should use persistent local **Parquet** where appropriate on the separately deployed Python host. Lovable's worker filesystem is not a substitute for that cache. This phase creates no cache files, storage service or database. The future Python host needs an explicitly provisioned writable persistent volume if persistence across restarts is required.

Avoid repeatedly downloading identical historical coverage. Cache keys must distinguish provider, symbol/currency, date coverage, frequency, adjustment mode, normalization/schema version and applicable provider/library version. A download with different adjustment semantics is not interchangeable data.

Every cached dataset retains provider, asset/currency, covered historical range, UTC retrieval time and freshness information. Preserve session/effective dates, known completion/availability metadata and provenance. Historical observations can be revised; retrieval timestamp is not a historical publication timestamp. Refresh/revision policy and retention duration remain operational decisions.

Write persistent files atomically: stage a complete file on the same filesystem, validate its schema/coverage/readability, then atomically replace the intended cache entry. Concurrent writers require a locking or equivalent consistency strategy. Never expose half-written Parquet or overwrite a valid cache with an invalid response. Treat unreadable/corrupted data as a diagnostic, not as valid cached history.

### Current quote cache

Current market quotes use a separate short-lived cache. Default TTL is **60 seconds**, measured from the backend retrieval time, independent of the quote's own market timestamp. A recently fetched quote can still be old; show both timestamps and its stale status. Quotes must not replace historical adjusted closes or trigger backtesting/Monte Carlo on refresh.

### NBU cache

Use a separate FX cache policy based on official effective dates and update cadence. Do not inherit the 60-second quote TTL or imply that NBU rates refresh every minute. Exact refresh interval, revalidation schedule, negative-cache behavior and historical revision handling require an implementation-stage operational decision.

### Provider failures

Valid cached data may be used during a provider failure with an explicit stale-data indicator, retrieval time, last validation time where available, age and failure reason. Validate requested coverage and temporal eligibility before reuse. Stale cache permission is not permission to fill missing prices or violate historical cutoffs.

Never present stale data as guaranteed current. If no valid eligible cache covers the request, return an explicit unavailable/error result. Timeouts, bounded retries/backoff and concurrency limits belong to future provider implementation; production values remain to be specified.

## 8. Validation and diagnostics

Validate at provider normalization, cache load, synchronization and pre-calculation boundaries:

- Duplicate dates/timestamps and conflicting duplicate observations; do not arbitrarily keep one.
- Missing required session prices or BTC candles.
- Nonfinite, zero or negative asset prices and FX rates.
- Wrong currency, unexpected provider columns, malformed dates or incompatible adjusted-price modes.
- Unexpected gaps relative to the relevant calendar; distinguish holidays from unexplained absences.
- Incorrect timezone/session mapping and UTC candle boundaries.
- Incomplete daily candles or sessions and future-effective rates.
- Unknown publication metadata, carried FX and cache freshness.
- Insufficient synchronized return observations.
- Corrupted caches, schema mismatch, wrong coverage or inconsistent metadata.

Future structured diagnostics should include code, severity, blocking/nonblocking status, provider, affected symbol/currency, dates, expected versus observed coverage, retrieval time, source effective/observation dates, known availability, carry/stale flags and a human-readable explanation. These are documentation requirements, not implemented field names or an approved API schema.

Preserve separate requested period, actual eligible period, calibration period, generated-at time and last completed valuation. Never hide a provider failure behind a successful-looking zero, placeholder result or unlabeled reduced sample.

## 9. Point-in-time limitations and unresolved assumptions

Historical **date alignment** prevents future session/candle/rate leakage, but today's adjusted Yahoo dataset can reflect subsequent corporate-action revisions. Without a versioned point-in-time archive, it cannot establish exactly what adjusted data was available historically. Do not claim perfect point-in-time realism from adjusted historical downloads.

NBU effective-date data without verified publication times provides only the stated daily convention, not exact historical intraday availability. No provider claim is made that those timestamps are supplied.

Before implementation, resolve calendar library/version, provider adjustment behavior, BTC candle-label verification, NBU publication metadata availability, provider usage rights, cache persistence/refresh/retention and concurrency, acceptable FX carry age if any, bounded retry/rate-limit settings and any partial-results mode. The confirmed UAH capital-input convention is documented in the financial specification: derive initial USD capital using the eligible official NBU rate at the first valuation date under this data alignment policy.

Look-ahead prevention, past-only FX alignment, completed candles, explicit missing/stale diagnostics and local Parquet/60-second quote-cache conventions are documented. No application functionality is implemented in this phase.