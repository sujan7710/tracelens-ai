import { render, screen } from "@testing-library/react";
import { IncidentSeverityBadge, IncidentStatusBadge, LevelBadge } from "../SeverityBadge";

describe("SeverityBadge components", () => {
  it("renders normalized log level badge", () => {
    render(<LevelBadge level="CRITICAL" />);
    expect(screen.getByText("CRITICAL")).toBeInTheDocument();
  });

  it("renders incident severity and status badges", () => {
    render(
      <>
        <IncidentSeverityBadge severity="high" />
        <IncidentStatusBadge status="investigating" />
      </>
    );
    expect(screen.getByText("high")).toBeInTheDocument();
    expect(screen.getByText("investigating")).toBeInTheDocument();
  });
});
