import { describe, expect, it, vi } from "vitest";

import { ApiError, createApiClient } from "@/lib/api/client";

const health = {
  schema_version: "1",
  status: "ok",
  backend: "available",
  api_version: "v1",
  app_version: "0.2.0",
  stage: "foundation",
  financial_engine: "not_implemented",
};

const json = (body: unknown, status = 200) =>
  new Response(JSON.stringify(body), { status, headers: { "content-type": "application/json" } });

describe("API client", () => {
  it("calls /api/v1/health on the configured base URL and returns typed data", async () => {
    const fetchImpl = vi.fn().mockResolvedValue(json(health));
    const client = createApiClient({ baseUrl: "https://api.example", fetchImpl });
    await expect(client.getHealth()).resolves.toEqual(health);
    expect(fetchImpl.mock.calls[0]?.[0]).toBe("https://api.example/api/v1/health");
  });

  it("refuses to request anything when no base URL is configured", async () => {
    const fetchImpl = vi.fn();
    const client = createApiClient({ baseUrl: null, fetchImpl });
    await expect(client.getHealth()).rejects.toMatchObject({ kind: "not_configured" });
    expect(fetchImpl).not.toHaveBeenCalled();
  });

  it("reports network failures as errors, never as data", async () => {
    const client = createApiClient({
      baseUrl: "https://api.example",
      fetchImpl: vi.fn().mockRejectedValue(new TypeError("Failed to fetch")),
    });
    await expect(client.getHealth()).rejects.toMatchObject({ kind: "network" });
  });

  it("parses the backend error envelope on HTTP errors", async () => {
    const client = createApiClient({
      baseUrl: "https://api.example",
      fetchImpl: vi.fn().mockResolvedValue(
        json(
          {
            error: {
              code: "not_found",
              message: "Asset 'X' is not in the catalog",
              request_id: "r1",
              details: null,
            },
          },
          404,
        ),
      ),
    });
    const error = await client.getAssets().catch((e: unknown) => e);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ kind: "http", status: 404, body: { code: "not_found" } });
  });

  it("rejects a 200 response that is not a valid health payload", async () => {
    const client = createApiClient({
      baseUrl: "https://api.example",
      fetchImpl: vi.fn().mockResolvedValue(json({ status: "ok" })),
    });
    await expect(client.getHealth()).rejects.toMatchObject({ kind: "invalid_response" });
  });

  it("times out instead of hanging", async () => {
    const fetchImpl = vi.fn(
      (_url: string, init?: RequestInit) =>
        new Promise<Response>((_, reject) => {
          init?.signal?.addEventListener("abort", () =>
            reject(new DOMException("aborted", "AbortError")),
          );
        }),
    );
    const client = createApiClient({
      baseUrl: "https://api.example",
      fetchImpl: fetchImpl as typeof fetch,
      timeoutMs: 10,
    });
    await expect(client.getHealth()).rejects.toMatchObject({ kind: "timeout" });
  });
});
