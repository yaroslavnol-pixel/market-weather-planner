import { FlaskConical } from "lucide-react";

import { Badge } from "@/components/ui/badge";

/** Marks content that shows synthetic demo fixtures, never real results. */
export function DemoLabel() {
  return (
    <Badge variant="warning" className="gap-1 font-mono text-meta">
      <FlaskConical className="size-3" aria-hidden />
      DEMO
    </Badge>
  );
}
