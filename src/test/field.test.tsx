import { render, screen } from "@testing-library/react";

import { Field } from "@/components/ui/field";
import { Input } from "@/components/ui/input";

describe("Field", () => {
  it("links the label and shows the error as the control's description", () => {
    render(
      <Field label="Початковий капітал" unit="UAH" description="Підказка" error="Обов'язкове поле">
        <Input />
      </Field>,
    );
    const input = screen.getByLabelText("Початковий капітал");
    expect(input).toHaveAttribute("aria-invalid", "true");
    expect(input).toHaveAccessibleDescription("Обов'язкове поле");
    expect(screen.queryByText("Підказка")).toBeNull();
  });

  it("uses the helper text when there is no error", () => {
    render(
      <Field label="Дата" description="Формат РРРР-ММ-ДД">
        <Input />
      </Field>,
    );
    const input = screen.getByLabelText("Дата");
    expect(input).not.toHaveAttribute("aria-invalid");
    expect(input).toHaveAccessibleDescription("Формат РРРР-ММ-ДД");
  });
});
