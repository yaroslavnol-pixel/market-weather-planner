import { expect, it, vi } from "vitest";
import { createApiClient } from "@/lib/api/client";
import { result, request } from "./backtest-fixture";
const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
it("POSTs the validated portfolio and returns the actual backend values", async () => {
  const fetchImpl = vi.fn().mockResolvedValue(json(result));
  const client = createApiClient({ baseUrl: "https://backend.test", fetchImpl });
  expect(await client.runBacktest(request)).toEqual(result);
  expect(fetchImpl.mock.calls[0]?.[0]).toBe("https://backend.test/api/v1/portfolio/backtest");
  const init: RequestInit = fetchImpl.mock.calls[0]?.[1];
  expect(init.method).toBe("POST");
  expect(init.headers).toEqual({ Accept: "application/json", "Content-Type": "application/json" });
  expect(init.body).toBe(JSON.stringify(request));
});
it.each([
  { ...result, summary: { ...result.summary, valuation_count: 3 } },
  { ...result, time_series: [{ date: "2024-01-30", value_usd: 100 }, result.time_series[1]] },
  { ...result, metadata: { ...result.metadata, initial_exchange_rate: null } },
  { ...result, warnings: null },
])("rejects malformed backtest responses instead of showing success", async (body) => {
  const client = createApiClient({
    baseUrl: "https://backend.test",
    fetchImpl: vi.fn().mockResolvedValue(json(body)),
  });
  await expect(client.runBacktest(request)).rejects.toMatchObject({ kind: "invalid_response" });
});
it("surfaces missing observations and centralized backend errors with no demo fallback", async () => {
  const body = {
    error: {
      code: "missing_market_data",
      message: "Missing SPY",
      request_id: "test",
      details: { missing: ["2024-01-31"] },
    },
  };
  const client = createApiClient({
    baseUrl: "https://backend.test",
    fetchImpl: vi.fn().mockResolvedValue(json(body, 422)),
  });
  await expect(client.runBacktest(request)).rejects.toMatchObject({
    status: 422,
    body: body.error,
  });
});
it("reports unconfigured and unavailable backends honestly", async () => {
  await expect(createApiClient({ baseUrl: null }).runBacktest(request)).rejects.toMatchObject({
    kind: "not_configured",
  });
  await expect(
    createApiClient({
      baseUrl: "https://backend.test",
      fetchImpl: vi.fn().mockRejectedValue(new Error("offline")),
    }).runBacktest(request),
  ).rejects.toMatchObject({ kind: "network" });
});
