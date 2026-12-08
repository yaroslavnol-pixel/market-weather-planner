import { createFileRoute } from "@tanstack/react-router";
import { Workspace, workspaceHead } from "@/features/workspace/workspace";
export const Route = createFileRoute("/comparison")({
  head: () =>
    workspaceHead("Порівняння стратегій", "Порівняння портфелів за однакових історичних умов."),
  component: () => <Workspace view="comparison" />,
});
