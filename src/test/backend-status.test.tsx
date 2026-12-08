import { readFileSync } from "node:fs";
import path from "node:path";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

import { BackendStatusBadge } from "@/components/backend-status-badge";
import { createApiClient } from "@/lib/api/client";
import type { HealthResponse } from "@/lib/api/types";
import { deriveBackendConnection, useBackendStatus } from "@/hooks/use-backend-status";

const health: HealthResponse = {
  schema_version: "1",
  status: "ok",
  backend: "available",
  api_version: "v1",
  app_version: "0.2.0",
  stage: "foundation",
  financial_engine: "not_implemented",
};

function Probe({ fetchImpl, configured }: { fetchImpl: typeof fetch; configured: boolean }) {
  const client = createApiClient({ baseUrl: configured ? "https://api.example" : null, fetchImpl });
  return <BackendStatusBadge connection={useBackendStatus(client, configured)} />;
}

function renderProbe(fetchImpl: typeof fetch, configured = true) {
  const qc = new QueryClient({ defaultOptions: { queries: { retry: false } } });
  return render(
    <QueryClientProvider client={qc}>
      <Probe fetchImpl={fetchImpl} configured={configured} />
    </QueryClientProvider>,
  );
}

describe("backend connection state", () => {
  it("is connected only with a health response", () => {
    expect(
      deriveBackendConnection({ configured: true, isPending: false, data: health, error: null })
        .state,
    ).toBe("connected");
    expect(
      deriveBackendConnection({ configured: true, isPending: true, data: undefined, error: null })
        .state,
    ).toBe("checking");
    expect(
      deriveBackendConnection({
        configured: true,
        isPending: false,
        data: undefined,
        error: new Error("x"),
      }).state,
    ).toBe("unavailable");
    expect(
      deriveBackendConnection({ configured: false, isPending: false, data: health, error: null })
        .state,
    ).toBe("not_configured");
  });

  it("shows 'підключено' when the backend responds", async () => {
    renderProbe(
      vi
        .fn()
        .mockResolvedValue(
          new Response(JSON.stringify(health), { status: 200 }),
        ) as unknown as typeof fetch,
    );
    expect(await screen.findByText("підключено")).toBeInTheDocument();
    expect(screen.getByTestId("backend-status")).toHaveAttribute("data-state", "connected");
  });

  it("shows 'недоступний' when the backend does not respond", async () => {
    renderProbe(
      vi.fn().mockRejectedValue(new TypeError("Failed to fetch")) as unknown as typeof fetch,
    );
    expect(await screen.findByText("недоступний", {}, { timeout: 4000 })).toBeInTheDocument();
    expect(screen.queryByText("підключено")).not.toBeInTheDocument();
  });

  it("shows 'не налаштовано' and makes no request without a base URL", () => {
    const fetchImpl = vi.fn();
    renderProbe(fetchImpl as unknown as typeof fetch, false);
    expect(screen.getByText("не налаштовано")).toBeInTheDocument();
    expect(fetchImpl).not.toHaveBeenCalled();
  });
});

describe("demo data isolation", () => {
  it("the API layer never imports demo fixtures", () => {
    for (const file of [
      "src/lib/api/client.ts",
      "src/lib/api/types.ts",
      "src/hooks/use-backend-status.ts",
      "src/lib/api/request-state.ts",
    ]) {
      const source = readFileSync(path.resolve(process.cwd(), file), "utf8");
      expect(source).not.toMatch(/demo-fixtures/);
    }
  });
});
