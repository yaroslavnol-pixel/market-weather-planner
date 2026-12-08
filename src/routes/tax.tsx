import { createFileRoute } from "@tanstack/react-router";
import { Workspace, workspaceHead } from "@/features/workspace/workspace";
export const Route = createFileRoute("/tax")({
  head: () =>
    workspaceHead(
      "Податковий аналіз",
      "Статус податкової моделі та обмеження розрахунків для українських інвесторів.",
    ),
  component: () => <Workspace view="tax" />,
});
