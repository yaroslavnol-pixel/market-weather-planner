import * as React from "react";

import { cn } from "@/lib/utils";
import { Label } from "@/components/ui/label";

export interface FieldProps {
  /** Visible label text. */
  label: React.ReactNode;
  /** Optional hint shown below the control. Hidden while an error is shown. */
  description?: React.ReactNode;
  /** Error message; marks the control aria-invalid and links it via aria-describedby. */
  error?: React.ReactNode;
  /** Suffix shown next to the label, e.g. a unit ("UAH", "%"). */
  unit?: React.ReactNode;
  className?: string;
  /** Exactly one control element (Input, SelectTrigger, ...). Receives id and aria props. */
  children: React.ReactElement<Record<string, unknown>>;
}

/**
 * Label + control + helper/error layout. Works standalone or inside
 * react-hook-form (pass fieldState.error?.message as `error`).
 */
function Field({ label, description, error, unit, className, children }: FieldProps) {
  const generatedId = React.useId();
  const childId = children.props["id"];
  const id = typeof childId === "string" ? childId : generatedId;
  const descriptionId = `${id}-description`;
  const errorId = `${id}-error`;
  const describedBy = error ? errorId : description ? descriptionId : undefined;

  return (
    <div className={cn("flex min-w-0 flex-col gap-1.5", className)}>
      <div className="flex items-baseline justify-between gap-2">
        <Label htmlFor={id} className="text-label text-text-secondary">
          {label}
        </Label>
        {unit ? <span className="text-meta text-muted-foreground">{unit}</span> : null}
      </div>
      {React.cloneElement(children, {
        id,
        "aria-invalid": error ? true : undefined,
        "aria-describedby": describedBy,
      })}
      {error ? (
        <p id={errorId} role="alert" className="text-caption text-negative">
          {error}
        </p>
      ) : description ? (
        <p id={descriptionId} className="text-caption text-muted-foreground">
          {description}
        </p>
      ) : null}
    </div>
  );
}

export { Field };
