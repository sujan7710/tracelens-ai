import { render, screen } from "@testing-library/react";
import { MarkdownView } from "../MarkdownView";

describe("MarkdownView", () => {
  it("renders headings, lists, and inline code safely", () => {
    render(
      <MarkdownView
        content={"# Runbook Title\n\n## Steps\n- Inspect `pg_stat_activity`\n- Verify **max_connections**"}
      />
    );
    expect(screen.getByText("Runbook Title")).toBeInTheDocument();
    expect(screen.getByText("Steps")).toBeInTheDocument();
    expect(screen.getByText("pg_stat_activity")).toBeInTheDocument();
    expect(screen.getByText("max_connections")).toBeInTheDocument();
  });
});
