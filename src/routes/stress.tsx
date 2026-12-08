import { createFileRoute } from "@tanstack/react-router";
import { Workspace, workspaceHead } from "@/features/workspace/workspace";
export const Route = createFileRoute("/stress")({
  head: () =>
    workspaceHead(
      "Стрес-тестування",
      "Корельований Монте-Карло, розподіли сценаріїв, VaR та CVaR.",
    ),
  component: () => <Workspace view="stress" />,
});
