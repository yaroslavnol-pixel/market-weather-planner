/**
 * Browser-safe configuration. The Python FastAPI backend URL is supplied via
 * VITE_API_BASE_URL; it is never hard-coded. No requests are made here — the
 * API client is introduced in Phase 3.
 */
let sessionBaseUrl: string | null = null;
export function setSessionBaseUrl(value: string) {
  sessionBaseUrl = value;
}
export function getApiBaseUrl(): string | null {
  if (sessionBaseUrl) return sessionBaseUrl;
  const value = import.meta.env["VITE_API_BASE_URL"];
  return typeof value === "string" && value.trim() !== "" ? value.trim().replace(/\/+$/, "") : null;
}
