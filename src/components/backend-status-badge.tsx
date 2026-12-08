import { CircleCheck, Loader2, Plug, Unplug } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import type { BackendConnection } from "@/hooks/use-backend-status";

const VIEW = {
  not_configured: {
    variant: "neutral",
    label: "не налаштовано",
    Icon: Plug,
    title: "Адресу Python Backend (VITE_API_BASE_URL) не задано",
  },
  checking: {
    variant: "neutral",
    label: "перевірка…",
    Icon: Loader2,
    title: "Перевіряємо з'єднання з Python Backend",
  },
  connected: {
    variant: "success",
    label: "підключено",
    Icon: CircleCheck,
    title: "Python Backend відповідає",
  },
  unavailable: {
    variant: "error",
    label: "недоступний",
    Icon: Unplug,
    title: "Python Backend не відповідає",
  },
} as const;

export function BackendStatusBadge({ connection }: { connection: BackendConnection }) {
  const view = VIEW[connection.state];
  const title =
    connection.state === "connected"
      ? `${view.title} · API ${connection.health.api_version} · v${connection.health.app_version}`
      : view.title;
  return (
    <Badge
      variant={view.variant}
      className="gap-1.5"
      title={title}
      data-testid="backend-status"
      data-state={connection.state}
    >
      <view.Icon
        className={connection.state === "checking" ? "size-3 animate-spin" : "size-3"}
        aria-hidden
      />
      <span className="hidden sm:inline">Python Backend:</span> {view.label}
    </Badge>
  );
}
