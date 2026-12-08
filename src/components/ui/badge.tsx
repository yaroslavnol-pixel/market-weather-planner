import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";

import { cn } from "@/lib/utils";

const badgeVariants = cva(
  "inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-label whitespace-nowrap",
  {
    variants: {
      variant: {
        default: "border-transparent bg-selected text-selected-foreground",
        neutral: "border-border bg-muted text-text-secondary",
        secondary: "border-border bg-muted text-text-secondary",
        success: "border-transparent bg-positive-muted text-positive",
        warning: "border-transparent bg-warning-muted text-warning",
        error: "border-transparent bg-negative-muted text-negative",
        destructive: "border-transparent bg-negative-muted text-negative",
        info: "border-transparent bg-info-muted text-info",
        outline: "border-border text-foreground",
      },
    },
    defaultVariants: {
      variant: "default",
    },
  },
);

export interface BadgeProps
  extends React.HTMLAttributes<HTMLDivElement>, VariantProps<typeof badgeVariants> {}

function Badge({ className, variant, ...props }: BadgeProps) {
  return <div className={cn(badgeVariants({ variant }), className)} {...props} />;
}

export { Badge, badgeVariants };
