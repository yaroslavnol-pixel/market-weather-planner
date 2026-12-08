import { clsx, type ClassValue } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// Custom type-scale utilities from src/styles.css. Without registering them,
// tailwind-merge treats e.g. `text-page-title` as a text color and drops it when a
// color class such as `text-foreground` follows, shrinking every heading.
const twMerge = extendTailwindMerge({
  extend: {
    classGroups: {
      "font-size": [
        {
          text: [
            "page-title",
            "section-title",
            "subsection-title",
            "card-title",
            "body",
            "label",
            "caption",
            "meta",
            "value",
            "value-lg",
          ],
        },
      ],
    },
  },
});

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}
