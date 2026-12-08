import { afterEach, describe, expect, it, vi } from "vitest";

afterEach(() => {
  vi.unstubAllEnvs();
  vi.resetModules();
});

describe("financial service configuration", () => {
  it("uses the owner's confirmed public deployment by default", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "");
    const { getApiBaseUrl } = await import("@/config/env");
    expect(getApiBaseUrl()).toBe("https://investment-portfolio-backend-xr90.onrender.com");
  });

  it("preserves deployment and session overrides", async () => {
    vi.stubEnv("VITE_API_BASE_URL", "https://deployment.example///");
    const { getApiBaseUrl, setSessionBaseUrl } = await import("@/config/env");
    expect(getApiBaseUrl()).toBe("https://deployment.example");
    setSessionBaseUrl("https://session.example");
    expect(getApiBaseUrl()).toBe("https://session.example");
  });
});