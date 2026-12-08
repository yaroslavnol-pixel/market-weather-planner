import { createFileRoute } from "@tanstack/react-router";
import { Workspace, workspaceHead } from "@/features/workspace/workspace";
export const Route = createFileRoute("/settings")({
  head: () =>
    workspaceHead(
      "Дані та налаштування",
      "Підключення фінансового сервісу, джерела даних та припущення моделі.",
    ),
  component: () => <Workspace view="settings" />,
});
