import {
  aggregateAnomaliesByType,
  aggregateIncidentSeverities,
  aggregateIncidentsByService,
  getInvestigationState,
} from "../investigation";
import type { AnomalyFindingRead, IncidentRead } from "../../types";

const sampleIncidents: IncidentRead[] = [
  {
    id: 1,
    title: "DB Failure",
    severity: "critical",
    status: "investigating",
    affected_service: "order-service",
    summary: "Pool exhausted",
    root_cause_hint: null,
    analysis_source: "groq",
    correlation_key: null,
    log_count: 10,
    error_count: 8,
    started_at: null,
    ended_at: null,
    created_at: "2026-12-29T08:00:00Z",
    updated_at: "2026-12-29T08:00:00Z",
    evidence_count: 10,
  },
  {
    id: 2,
    title: "Auth Spike",
    severity: "high",
    status: "open",
    affected_service: "auth-service",
    summary: "401 surge",
    root_cause_hint: null,
    analysis_source: "deterministic_fallback",
    correlation_key: null,
    log_count: 6,
    error_count: 5,
    started_at: null,
    ended_at: null,
    created_at: "2026-12-29T09:00:00Z",
    updated_at: "2026-12-29T09:00:00Z",
    evidence_count: 6,
  },
];

describe("investigation utilities", () => {
  it("aggregates anomalies by type accurately", () => {
    const map: Record<number, AnomalyFindingRead[]> = {
      1: [
        { anomaly_id: "ANM-1", anomaly_type: "error_burst", severity: "HIGH", affected_service: "order-service", time_window_start: null, time_window_end: null, explanation: "", evidence_ids: [], detection_method: "", metrics: {} },
        { anomaly_id: "ANM-2", anomaly_type: "error_burst", severity: "HIGH", affected_service: "order-service", time_window_start: null, time_window_end: null, explanation: "", evidence_ids: [], detection_method: "", metrics: {} },
        { anomaly_id: "ANM-3", anomaly_type: "critical_outage", severity: "CRITICAL", affected_service: "order-service", time_window_start: null, time_window_end: null, explanation: "", evidence_ids: [], detection_method: "", metrics: {} },
      ],
    };
    const agg = aggregateAnomaliesByType(map);
    expect(agg[0]).toEqual({ type: "error_burst", label: "Error Burst", count: 2 });
    expect(agg[1]).toEqual({ type: "critical_outage", label: "Critical Outage", count: 1 });
  });

  it("aggregates incident severities and services", () => {
    const sevs = aggregateIncidentSeverities(sampleIncidents);
    expect(sevs.find((s) => s.severity === "critical")?.count).toBe(1);
    expect(sevs.find((s) => s.severity === "high")?.count).toBe(1);

    const svcs = aggregateIncidentsByService(sampleIncidents);
    expect(svcs[0].service).toBe("order-service");
    expect(svcs[0].errors).toBe(8);
  });

  it("computes investigation states accurately", () => {
    expect(getInvestigationState(sampleIncidents[0])).toBe("investigated");
    expect(getInvestigationState(sampleIncidents[1])).toBe("not_investigated");
  });
});
