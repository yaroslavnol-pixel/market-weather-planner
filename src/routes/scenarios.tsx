import { createFileRoute } from "@tanstack/react-router";
import { Workspace, workspaceHead } from "@/features/workspace/workspace";
export const Route = createFileRoute("/scenarios")({
  head: () =>
    workspaceHead(
      "Гіпотетичні сценарії",
      "Миттєві цінові та валютні шоки для історичного портфеля, окремо від ринкових спостережень.",
    ),
  component: () => <Workspace view="scenarios" />,
});
