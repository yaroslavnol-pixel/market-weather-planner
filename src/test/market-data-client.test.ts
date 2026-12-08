import { describe, expect, it, vi } from "vitest";

import { ApiError, createApiClient } from "@/lib/api/client";
import { toRequestState } from "@/lib/api/request-state";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

const range = { start_date: "2024-01-01", end_date: "2024-01-05" };
const history = {
  schema_version: "1",
  symbol: "SPY",
  provider: "yahoo_finance",
  asset: { symbol: "SPY" },
  requested_range: range,
  actual_range: { start_date: "2024-01-02", end_date: "2024-01-02" },
  observation_count: 1,
  data_status: "complete",
  warnings: [],
  retrieved_at: "2024-01-06T00:00:00Z",
  cache: { hit: false, cached_at: null },
  observations: [{ symbol: "SPY", date: "2024-01-02", close: 472.65, adjusted_close: 457.67 }],
};
const fx = {
  ...history,
  currency: "USD",
  base_currency: "UAH",
  source: "nbu",
  observations: [{ date: "2024-01-02", currency_code: "USD", rate: 38.0144 }],
};
const errorBody = (code: string, status: number) =>
  json({ error: { code, message: code, request_id: "r", details: null } }, status);

describe("market data API methods", () => {
  it("requests price history with encoded query parameters", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(json(history));
    const client = createApiClient({ baseUrl: "https://api.example", fetchImpl });
    const data = await client.getMarketHistory({ symbol: "BTC-USD", ...range });
    expect(data.observations[0]?.adjusted_close).toBe(457.67);
    expect(fetchImpl.mock.calls[0]?.[0]).toBe(
      "https://api.example/api/v1/market-data/history?symbol=BTC-USD&start_date=2024-01-01&end_date=2024-01-05",
    );
  });

  it("requests NBU exchange-rate history", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(json(fx));
    const client = createApiClient({ baseUrl: "https://api.example", fetchImpl });
    const data = await client.getExchangeRateHistory({ currency: "USD", ...range });
    expect(data.observations[0]?.rate).toBe(38.0144);
    expect(String(fetchImpl.mock.calls[0]?.[0])).toContain(
      "/api/v1/exchange-rates/history?currency=USD",
    );
  });

  it("rejects a payload whose count does not match its observations", async () => {
    const client = createApiClient({
      baseUrl: "https://api.example",
      fetchImpl: vi.fn().mockResolvedValue(json({ ...history, observation_count: 5 })),
    });
    await expect(client.getMarketHistory({ symbol: "SPY", ...range })).rejects.toMatchObject({
      kind: "invalid_response",
    });
  });

  it("surfaces backend error codes", async () => {
    const client = createApiClient({
      baseUrl: "https://api.example",
      fetchImpl: vi.fn().mockResolvedValue(errorBody("unsupported_symbol", 422)),
    });
    await expect(client.getMarketHistory({ symbol: "AAPL", ...range })).rejects.toMatchObject({
      status: 422,
      body: { code: "unsupported_symbol" },
    });
  });
});

describe("request state mapping", () => {
  const http = (code: string, status: number) =>
    new ApiError("http", code, status, { code, message: code, request_id: null, details: null });

  it("maps loading, success, empty and error consistently", () => {
    expect(
      toRequestState({ enabled: true, isPending: true, data: undefined, error: null }).kind,
    ).toBe("loading");
    expect(toRequestState({ enabled: true, isPending: false, data: 1, error: null })).toEqual({
      kind: "success",
      data: 1,
    });
    expect(
      toRequestState({
        enabled: true,
        isPending: false,
        data: undefined,
        error: http("no_data", 404),
      }).kind,
    ).toBe("empty");
    expect(
      toRequestState({ enabled: false, isPending: false, data: undefined, error: null }).kind,
    ).toBe("idle");
  });

  it("reports provider failures as errors without any substitute data", () => {
    const state = toRequestState({
      enabled: true,
      isPending: false,
      data: undefined,
      error: http("provider_http_error", 502),
    });
    expect(state).toEqual({
      kind: "error",
      code: "provider_http_error",
      message: expect.stringContaining("Дані не підставляються"),
    });
    expect("data" in state).toBe(false);
  });

  it("maps network and timeout failures", () => {
    expect(
      toRequestState({
        enabled: true,
        isPending: false,
        data: undefined,
        error: new ApiError("network", "x"),
      }),
    ).toMatchObject({ code: "network" });
    expect(
      toRequestState({
        enabled: true,
        isPending: false,
        data: undefined,
        error: new ApiError("timeout", "x"),
      }),
    ).toMatchObject({ code: "timeout" });
  });
});
