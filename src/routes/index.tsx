import { createFileRoute } from "@tanstack/react-router";
import { Workspace, workspaceHead } from "@/features/workspace/workspace";
export const Route = createFileRoute("/")({
  head: () =>
    workspaceHead(
      "Огляд портфеля",
      "Історична аналітика інвестиційного портфеля для українських інвесторів: дохідність, ризик і валютний вплив.",
    ),
  component: () => <Workspace view="overview" />,
});
