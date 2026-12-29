import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { SettingsPage } from "../SettingsPage";

describe("SettingsPage", () => {
  it("shows Groq provider status and triggers live verification on button click", async () => {
    const onRefreshStatus = vi.fn().mockResolvedValue(undefined);
    render(
      <SettingsPage
        health={{
          status: "ok",
          service: "TraceLens AI",
          version: "0.1.0",
          environment: "development",
          database: "healthy",
          timestamp: "2026-12-29T10:00:00Z",
          counts: { files: 3, logs: 175, incidents: 3, knowledge_docs: 8 },
          llm_provider: "groq",
          llm_configured: true,
          llm_model: "openai/gpt-oss-120b",
          max_upload_size_mb: 10,
        }}
        llmStatus={{
          provider: "groq",
          model: "openai/gpt-oss-120b",
          api_key_status: "configured",
          available: true,
          mode: "groq",
          verified: true,
          model_found: true,
          available_models_sample: ["openai/gpt-oss-120b"],
          message: "Groq API verified and model is available.",
          error_type: null,
          fallback_enabled: true,
        }}
        onRefreshStatus={onRefreshStatus}
        onResetDemos={vi.fn().mockResolvedValue(undefined)}
        onNotify={vi.fn()}
      />
    );

    expect(screen.getByText("Connected")).toBeInTheDocument();
    expect(screen.getAllByText("openai/gpt-oss-120b").length).toBeGreaterThanOrEqual(1);
    expect(screen.queryByText(/gsk_/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByText("Test Groq Connection"));
    await waitFor(() => expect(onRefreshStatus).toHaveBeenCalledWith(true));
  });
});
