import { createFileRoute } from "@tanstack/react-router";
import { Workspace, workspaceHead } from "@/features/workspace/workspace";
export const Route = createFileRoute("/backtest")({
  head: () =>
    workspaceHead(
      "Історичний бектест",
      "Реальні історичні ціни Yahoo Finance, курси НБУ та щомісячне ребалансування.",
    ),
  component: () => <Workspace view="backtest" />,
});
