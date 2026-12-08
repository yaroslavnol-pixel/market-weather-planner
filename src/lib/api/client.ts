/**
 * The single module that talks to the Python FastAPI backend. Never imports demo
 * fixtures and never substitutes values when a request fails.
 */
import { getApiBaseUrl, setSessionBaseUrl } from "@/config/env";
import {
  isTaxResponse,
  isScenarioResponse,
  type TaxRequest,
  type ScenarioRequest,
} from "./analysis-schema";
import { isBacktestResponse } from "./backtest-schema";
import { isStressTestResponse } from "./stress-schema";

import type { IsoDate } from "@/types/domain";

import type {
  ApiErrorBody,
  BacktestRequest,
  BacktestResponse,
  AssetCatalogResponse,
  ExchangeRateHistoryResponse,
  MarketDataHistoryResponse,
  HealthResponse,
  SystemStatusResponse,
  StressTestRequest,
} from "./types";

export type ApiErrorKind = "not_configured" | "network" | "timeout" | "http" | "invalid_response";

export class ApiError extends Error {
  readonly kind: ApiErrorKind;
  readonly status: number | null;
  readonly body: ApiErrorBody | null;

  constructor(
    kind: ApiErrorKind,
    message: string,
    status: number | null = null,
    body: ApiErrorBody | null = null,
  ) {
    super(message);
    this.name = "ApiError";
    this.kind = kind;
    this.status = status;
    this.body = body;
  }
}

export interface ApiClientOptions {
  baseUrl: string | null;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
}

function isErrorEnvelope(value: unknown): value is { error: ApiErrorBody } {
  if (typeof value !== "object" || value === null || !("error" in value)) return false;
  const err = (value as { error: unknown }).error;
  return typeof err === "object" && err !== null && "code" in err && "message" in err;
}

/** Provider calls can take longer than health checks (backend provider timeout + cache write). */
const HISTORY_TIMEOUT_MS = 30_000;

/** Source data retrieval plus the simulation itself. */
const STRESS_TIMEOUT_MS = 120_000;

export interface HistoryQuery {
  start_date: IsoDate;
  end_date: IsoDate;
}

function toSearch(params: Record<string, string>): string {
  return new URLSearchParams(params).toString();
}

export function createApiClient({ baseUrl, fetchImpl, timeoutMs = 8000 }: ApiClientOptions) {
  async function request<T>(
    path: string,
    validate: (v: unknown) => v is T,
    signal?: AbortSignal,
    requestTimeoutMs: number = timeoutMs,
    input?:
      | BacktestRequest
      | StressTestRequest
      | TaxRequest
      | ScenarioRequest
      | { portfolios: BacktestRequest[] },
  ): Promise<T> {
    if (!baseUrl) throw new ApiError("not_configured", "VITE_API_BASE_URL is not set");
    const doFetch = fetchImpl ?? globalThis.fetch.bind(globalThis);
    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort("timeout"), requestTimeoutMs);
    const onAbort = () => controller.abort(signal?.reason);
    signal?.addEventListener("abort", onAbort);

    let response: Response;
    let payload: unknown = null;
    try {
      response = await doFetch(`${baseUrl}/api/v1${path}`, {
        method: input ? "POST" : "GET",
        headers: {
          Accept: "application/json",
          ...(input ? { "Content-Type": "application/json" } : {}),
        },
        ...(input ? { body: JSON.stringify(input) } : {}),
        signal: controller.signal,
      });
      // The timeout covers both headers and the response body.
      try {
        payload = await response.json();
      } catch (error) {
        if (controller.signal.aborted) throw error;
        payload = null;
      }
    } catch (error) {
      if (controller.signal.aborted && controller.signal.reason === "timeout") {
        throw new ApiError("timeout", `Request to ${path} timed out`);
      }
      throw new ApiError("network", error instanceof Error ? error.message : "Network error");
    } finally {
      clearTimeout(timer);
      signal?.removeEventListener("abort", onAbort);
    }

    if (!response.ok) {
      const body = isErrorEnvelope(payload) ? payload.error : null;
      throw new ApiError("http", body?.message ?? `HTTP ${response.status}`, response.status, body);
    }
    if (!validate(payload)) {
      throw new ApiError(
        "invalid_response",
        `Unexpected response shape from ${path}`,
        response.status,
      );
    }
    return payload;
  }

  return {
    compareStrategies: (input: { portfolios: BacktestRequest[] }) =>
      request(
        "/portfolio/compare",
        (value: unknown): value is BacktestResponse[] =>
          Array.isArray(value) &&
          value.length >= 2 &&
          value.length <= 4 &&
          value.every(isBacktestResponse),
        undefined,
        240_000,
        input,
      ),
    estimateTax: (input: TaxRequest) =>
      request("/portfolio/tax-estimate", isTaxResponse, undefined, 30_000, input),
    analyzeScenario: (input: ScenarioRequest) =>
      request("/portfolio/scenario", isScenarioResponse, undefined, 120_000, input),
    runBacktest: (input: BacktestRequest, signal?: AbortSignal) =>
      request("/portfolio/backtest", isBacktestResponse, signal, 120_000, input),
    /** Monte Carlo stress test calculated by the backend; the response is validated before use. */
    runStressTest: (input: StressTestRequest, signal?: AbortSignal) =>
      request("/portfolio/stress-test", isStressTestResponse, signal, STRESS_TIMEOUT_MS, input),
    getHealth: (signal?: AbortSignal) => request("/health", isHealthResponse, signal),
    getSystemStatus: (signal?: AbortSignal) => request("/system/status", isSystemStatus, signal),
    getAssets: (signal?: AbortSignal) => request("/assets", isAssetCatalog, signal),
    /** Real historical prices from the backend's provider; never demo data. */
    getMarketHistory: (query: HistoryQuery & { symbol: string }, signal?: AbortSignal) =>
      request(
        `/market-data/history?${toSearch({ symbol: query.symbol, start_date: query.start_date, end_date: query.end_date })}`,
        isMarketHistory,
        signal,
        HISTORY_TIMEOUT_MS,
      ),
    /** Official NBU UAH-per-currency rates from the backend. */
    getExchangeRateHistory: (query: HistoryQuery & { currency: "USD" }, signal?: AbortSignal) =>
      request(
        `/exchange-rates/history?${toSearch({ currency: query.currency, start_date: query.start_date, end_date: query.end_date })}`,
        isExchangeRateHistory,
        signal,
        HISTORY_TIMEOUT_MS,
      ),
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;

function isObject(v: unknown): v is Record<string, unknown> {
  return typeof v === "object" && v !== null;
}

export function isHealthResponse(v: unknown): v is HealthResponse {
  return (
    isObject(v) &&
    v["status"] === "ok" &&
    v["backend"] === "available" &&
    typeof v["api_version"] === "string"
  );
}

function isSystemStatus(v: unknown): v is SystemStatusResponse {
  return isObject(v) && v["backend"] === "operational" && Array.isArray(v["services"]);
}

function isAssetCatalog(v: unknown): v is AssetCatalogResponse {
  return isObject(v) && Array.isArray(v["assets"]) && typeof v["count"] === "number";
}

function isHistory(v: unknown): v is Record<string, unknown> {
  return (
    isObject(v) &&
    Array.isArray(v["observations"]) &&
    typeof v["observation_count"] === "number" &&
    v["observation_count"] === v["observations"].length &&
    isObject(v["requested_range"]) &&
    isObject(v["actual_range"])
  );
}

function isMarketHistory(v: unknown): v is MarketDataHistoryResponse {
  return isHistory(v) && typeof v["symbol"] === "string" && typeof v["provider"] === "string";
}

function isExchangeRateHistory(v: unknown): v is ExchangeRateHistoryResponse {
  return isHistory(v) && v["base_currency"] === "UAH" && v["source"] === "nbu";
}

/** Default client configured from VITE_API_BASE_URL. */
export let apiClient = createApiClient({ baseUrl: getApiBaseUrl() });

export function configureApiClient(baseUrl: string) {
  setSessionBaseUrl(baseUrl);
  apiClient = createApiClient({ baseUrl });
}
