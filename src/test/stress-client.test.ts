import { describe, expect, it, vi } from "vitest";

import { ApiError, createApiClient } from "@/lib/api/client";
import { isStressTestResponse } from "@/lib/api/stress-schema";
import { stressResult } from "./stress-fixture";

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });
const input = {
  allocations: [{ symbol: "SPY", weight: 1 }],
  initial_capital_uah: 4000,
  simulations: 1000,
  horizon_sessions: 2,
  confidence: 0.95,
  seed: 42,
};
const clone = () => structuredClone(stressResult);

describe("runStressTest", () => {
  it("POSTs the request as JSON to the stress-test endpoint and returns the response", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(json(stressResult));
    const client = createApiClient({ baseUrl: "https://backend.test", fetchImpl });
    const data = await client.runStressTest(input);
    expect(data.results.tail_risk_usd.var).toBe(8);
    const [url, init] = fetchImpl.mock.calls[0] as [string, RequestInit];
    expect(url).toBe("https://backend.test/api/v1/portfolio/stress-test");
    expect(init.method).toBe("POST");
    expect(JSON.parse(String(init.body))).toEqual(input);
  });
  it("keeps the backend error code for 422 responses", async () => {
    const client = createApiClient({
      baseUrl: "https://backend.test",
      fetchImpl: vi.fn().mockResolvedValue(
        json(
          {
            error: {
              code: "stress_limit_exceeded",
              message: "too large",
              request_id: "r1",
              details: { violations: [] },
            },
          },
          422,
        ),
      ),
    });
    const error = await client.runStressTest(input).catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect((error as ApiError).status).toBe(422);
    expect((error as ApiError).body?.code).toBe("stress_limit_exceeded");
  });
  it("rejects a malformed success response instead of returning it", async () => {
    const broken = clone();
    broken.results.tail_risk_usd.var = Number.NaN;
    const client = createApiClient({
      baseUrl: "https://backend.test",
      fetchImpl: vi.fn().mockResolvedValue(json(broken)),
    });
    await expect(client.runStressTest(input)).rejects.toMatchObject({ kind: "invalid_response" });
  });
  it("reports network failures and an unconfigured backend", async () => {
    const offline = createApiClient({
      baseUrl: "https://backend.test",
      fetchImpl: vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    });
    await expect(offline.runStressTest(input)).rejects.toMatchObject({ kind: "network" });
    const none = createApiClient({ baseUrl: null, fetchImpl: vi.fn() });
    await expect(none.runStressTest(input)).rejects.toMatchObject({ kind: "not_configured" });
  });
});

describe("isStressTestResponse", () => {
  it("accepts the backend shape", () => expect(isStressTestResponse(stressResult)).toBe(true));
  it("rejects a missing block", () => {
    const { results: _results, ...rest } = clone();
    expect(isStressTestResponse(rest)).toBe(false);
  });
  it("rejects a histogram whose edges do not match its counts", () => {
    const broken = clone();
    broken.results.final_value_usd.histogram.counts = [1, 2];
    expect(isStressTestResponse(broken)).toBe(false);
  });
  it("rejects percentile paths shorter than the date axis", () => {
    const broken = clone();
    broken.results.percentile_paths.series[0]?.usd.pop();
    expect(isStressTestResponse(broken)).toBe(false);
  });
  it("rejects a probability outside 0–1", () => {
    const broken = clone();
    broken.results.loss_usd.probability_of_loss = 1.2;
    expect(isStressTestResponse(broken)).toBe(false);
  });
});
