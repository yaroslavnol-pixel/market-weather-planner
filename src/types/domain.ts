/**
 * Shared domain primitives. Types only — no financial calculations live in the
 * frontend (see docs/FRONTEND_ARCHITECTURE.md). Backend responses will be typed
 * against the Python service's OpenAPI schema in Phase 3.
 */

/** Currencies the platform reports in. Every displayed amount carries one. */
export type CurrencyCode = "USD" | "UAH";

/** The three independent valuation series defined in docs/FINANCIAL_MODEL.md. */
export type ValuationSeries = "usd" | "uah_gross" | "uah_net";

/** ISO 8601 calendar date, e.g. "2024-01-31". */
export type IsoDate = string;

/** ISO 8601 timestamp with timezone, e.g. "2024-01-31T21:00:00Z". */
export type IsoTimestamp = string;
