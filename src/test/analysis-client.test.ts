import { describe, it, expect, vi } from "vitest";
import { createApiClient } from "@/lib/api/client";
import type { TaxRequest } from "@/lib/api/analysis-schema";
import { result, request } from "./backtest-fixture";
const tax: TaxRequest = {
  tax_year: 2025,
  personal_income_rate: 0.18,
  military_rate: 0.05,
  disposals: [
    {
      operation_id: "sale-1",
      symbol: "SPY",
      acquisition_date: "2024-01-01",
      disposal_date: "2025-12-01",
      proceeds_uah: 120000,
      documented_cost_uah: 100000,
    },
  ],
};
const json = (v: unknown) =>
  new Response(JSON.stringify(v), { status: 200, headers: { "Content-Type": "application/json" } });
describe("Additive financial contracts", () => {
  it("sends completed disposals without calculating tax in the browser", async () => {
    const fetchImpl = vi
      .fn()
      .mockResolvedValue(
        json({
          schema_version: "1",
          model: "preliminary-realized-2025",
          tax_year: 2025,
          realized_profit_uah: 20000,
          taxable_profit_uah: 20000,
          personal_income_tax_uah: 3600,
          military_levy_uah: 1000,
          total_tax_uah: 4600,
          after_tax_realized_profit_uah: 15400,
          operation_count: 1,
          personal_income_rate: 0.18,
          military_rate: 0.05,
          assumptions: [],
          sources: [],
        }),
      );
    const client = createApiClient({ baseUrl: "https://financial.test", fetchImpl });
    const value = await client.estimateTax(tax);
    expect(value.total_tax_uah).toBe(4600);
    expect(fetchImpl.mock.calls[0]?.[0]).toBe(
      "https://financial.test/api/v1/portfolio/tax-estimate",
    );
    const init = fetchImpl.mock.calls[0]?.[1] as RequestInit | undefined;
    expect(JSON.parse(String(init?.body))).toEqual(tax);
  });
  it("rejects invalid tax results instead of substituting numbers", async () => {
    const client = createApiClient({
      baseUrl: "https://financial.test",
      fetchImpl: vi.fn().mockResolvedValue(json({ total_tax_uah: 4600 })),
    });
    await expect(client.estimateTax(tax)).rejects.toMatchObject({ kind: "invalid_response" });
  });
  it("requests a backend comparison snapshot and validates every result", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(json([result, result]));
    const client = createApiClient({ baseUrl: "https://financial.test", fetchImpl });
    expect(await client.compareStrategies({ portfolios: [request, request] })).toHaveLength(2);
    expect(fetchImpl.mock.calls[0]?.[0]).toBe("https://financial.test/api/v1/portfolio/compare");
  });
  it("rejects a comparison with an incomplete strategy result", async () => {
    const client = createApiClient({
      baseUrl: "https://financial.test",
      fetchImpl: vi.fn().mockResolvedValue(json([result, {}])),
    });
    await expect(
      client.compareStrategies({ portfolios: [request, request] }),
    ).rejects.toMatchObject({ kind: "invalid_response" });
  });
});
