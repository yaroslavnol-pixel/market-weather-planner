import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";

import { Heading } from "@/components/ui/typography";

describe("Heading", () => {
  it("keeps the page-title size class alongside the color class", () => {
    render(<Heading level="page">Заголовок</Heading>);
    const h1 = screen.getByRole("heading", { level: 1 });
    expect(h1).toHaveClass("text-page-title");
    expect(h1).toHaveClass("text-foreground");
  });
});
