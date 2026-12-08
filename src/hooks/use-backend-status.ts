import { useQuery } from "@tanstack/react-query";

import { getApiBaseUrl } from "@/config/env";
import { apiClient, type ApiClient } from "@/lib/api/client";
import type { HealthResponse } from "@/lib/api/types";

export type BackendConnection =
  | { state: "not_configured" }
  | { state: "checking" }
  | { state: "connected"; health: HealthResponse }
  | { state: "unavailable"; reason: string };

/** Pure mapping from query state to connection state; "connected" only with a real health response. */
export function deriveBackendConnection(input: {
  configured: boolean;
  isPending: boolean;
  data: HealthResponse | undefined;
  error: unknown;
}): BackendConnection {
  if (!input.configured) return { state: "not_configured" };
  if (input.data && !input.error) return { state: "connected", health: input.data };
  if (input.error) {
    return {
      state: "unavailable",
      reason: input.error instanceof Error ? input.error.message : "Unknown error",
    };
  }
  if (input.isPending) return { state: "checking" };
  return { state: "unavailable", reason: "No response" };
}

export function useBackendStatus(
  client: ApiClient = apiClient,
  configured = getApiBaseUrl() !== null,
) {
  const query = useQuery({
    queryKey: ["backend", "health"],
    queryFn: ({ signal }) => client.getHealth(signal),
    enabled: configured,
    retry: 1,
    refetchInterval: 60_000,
    refetchOnWindowFocus: true,
  });
  return deriveBackendConnection({
    configured,
    isPending: query.isPending,
    data: query.isError ? undefined : query.data,
    error: query.error,
  });
}
