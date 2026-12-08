import { createFileRoute } from "@tanstack/react-router";
import { Workspace, workspaceHead } from "@/features/workspace/workspace";
export const Route = createFileRoute("/currency")({
  head: () =>
    workspaceHead("Валютний ризик", "Дохідність портфеля у USD та UAH з історичними курсами НБУ."),
  component: () => <Workspace view="currency" />,
});
