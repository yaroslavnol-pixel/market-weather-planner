/**
 * Browser-safe configuration. The Python FastAPI backend URL is supplied via
 * VITE_API_BASE_URL overrides the confirmed public deployment. Session changes
 * override both. No requests are made here.
 */
let sessionBaseUrl: string | null = null;
export function setSessionBaseUrl(value: string) {
  sessionBaseUrl = value;
}
export function getApiBaseUrl(): string | null {
  if (sessionBaseUrl) return sessionBaseUrl;
  const value = import.meta.env["VITE_API_BASE_URL"];
  return typeof value === "string" && value.trim() !== ""
    ? value.trim().replace(/\/+$/, "")
    : "https://investment-portfolio-backend-xr90.onrender.com";
}
