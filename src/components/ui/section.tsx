import * as React from "react";

import { cn } from "@/lib/utils";
import { Heading, Description } from "@/components/ui/typography";

export interface SectionProps extends Omit<React.HTMLAttributes<HTMLElement>, "title"> {
  title?: React.ReactNode;
  description?: React.ReactNode;
  /** Controls aligned to the right of the title (buttons, toggles). */
  actions?: React.ReactNode;
}

/** Titled content block that separates analytical areas on a page. */
function Section({ title, description, actions, className, children, ...props }: SectionProps) {
  return (
    <section className={cn("flex flex-col gap-3", className)} {...props}>
      {title || actions ? (
        <div className="grid grid-cols-[minmax(0,1fr)_auto] items-end gap-3 border-b border-border-subtle pb-2">
          <div className="min-w-0">
            {title ? <Heading level="subsection">{title}</Heading> : null}
            {description ? <Description className="mt-0.5">{description}</Description> : null}
          </div>
          {actions ? <div className="flex shrink-0 items-center gap-2">{actions}</div> : null}
        </div>
      ) : null}
      {children}
    </section>
  );
}

export { Section };
