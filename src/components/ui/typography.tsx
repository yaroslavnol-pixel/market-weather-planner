import * as React from "react";

import { cn } from "@/lib/utils";

const headingStyles = {
  page: "text-page-title text-foreground",
  section: "text-section-title text-foreground",
  subsection: "text-subsection-title text-foreground",
  card: "text-card-title text-foreground",
} as const;

const defaultTag = { page: "h1", section: "h2", subsection: "h3", card: "h4" } as const;

export interface HeadingProps extends React.HTMLAttributes<HTMLHeadingElement> {
  level?: keyof typeof headingStyles;
  /** Override the HTML tag while keeping the visual level. */
  as?: "h1" | "h2" | "h3" | "h4" | "h5" | "h6";
}

function Heading({ level = "section", as, className, ...props }: HeadingProps) {
  const Tag = as ?? defaultTag[level];
  return <Tag className={cn(headingStyles[level], className)} {...props} />;
}

function Text({ className, ...props }: React.HTMLAttributes<HTMLParagraphElement>) {
  return <p className={cn("text-body text-text-secondary", className)} {...props} />;
}

function Description({ className, ...props }: React.HTMLAttributes<HTMLParagraphElement>) {
  return <p className={cn("text-caption text-muted-foreground", className)} {...props} />;
}

/** Small uppercase metadata (timestamps, sources, series labels). */
function Meta({ className, ...props }: React.HTMLAttributes<HTMLSpanElement>) {
  return <span className={cn("text-meta text-muted-foreground", className)} {...props} />;
}

export { Heading, Text, Description, Meta };
