import { fireEvent, render, screen } from "@testing-library/react";
import { IncidentChatPanel } from "../incident/IncidentChatPanel";

describe("IncidentChatPanel", () => {
  it("displays messages, AI source indicator, and clickable evidence citations", async () => {
    const onSend = vi.fn().mockResolvedValue(undefined);
    const onSelectEvidence = vi.fn();

    render(
      <IncidentChatPanel
        incidentId={1}
        sending={false}
        onSend={onSend}
        onSelectEvidence={onSelectEvidence}
        history={[
          {
            id: 1,
            incident_id: 1,
            role: "user",
            content: "What caused this?",
            evidence_ids: [],
            analysis_source: null,
            model_used: null,
            created_at: "2026-12-29T10:00:00Z",
          },
          {
            id: 2,
            incident_id: 1,
            role: "assistant",
            content: "Pool exhaustion caused upstream **HTTP 500** errors.",
            evidence_ids: ["EV-ABC123456789"],
            analysis_source: "groq",
            model_used: "openai/gpt-oss-120b",
            created_at: "2026-12-29T10:00:02Z",
          },
        ]}
      />
    );

    expect(screen.getByText("Groq LLM")).toBeInTheDocument();
    expect(screen.getByText("openai/gpt-oss-120b")).toBeInTheDocument();
    fireEvent.click(screen.getByText("EV-ABC123456789"));
    expect(onSelectEvidence).toHaveBeenCalledWith("EV-ABC123456789");

    fireEvent.click(screen.getByText("What happened before this failure?"));
    expect(onSend).toHaveBeenCalledWith("What happened before this failure?");
  });
});
