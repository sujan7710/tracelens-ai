import type { AnomalyFindingRead, IncidentRead } from "../types";

export interface DemoScenarioMeta {
  key: string;
  title: string;
  format: string;
  serviceMatch: string;
  issueType: string;
  description: string;
}

export const DEMO_SCENARIOS: DemoScenarioMeta[] = [
  {
    key: "db_connection_failure",
    title: "Database Connection Failure",
    format: ".log",
    serviceMatch: "order-service",
    issueType: "Pool Exhaustion & Cascading HTTP 500",
    description:
      "Healthy baseline followed by slow queries, HikariPool/PostgreSQL connection saturation, readiness probe failure, cross-service HTTP 500s, recovery, and 1 preserved malformed line.",
  },
  {
    key: "auth_failure_spike",
    title: "Authentication Failure Spike",
    format: ".json",
    serviceMatch: "auth-service",
    issueType: "Brute-Force Surge & JWT Rotation",
    description:
      "Concentrated 401 credential rejections from a single IP, 429 rate-limiting, stale JWKS signing key InvalidSignatureError failures, and isolated benign noise suppression.",
  },
  {
    key: "api_timeout_degradation",
    title: "API Timeout & Service Degradation",
    format: ".csv",
    serviceMatch: "payment-service",
    issueType: "Latency Cascade & Circuit Breaker",
    description:
      "Progressive p95 latency elevation, retry amplification, downstream read timeouts, 504 gateway errors, circuit breaker open state, SLA breach, and canary recovery.",
  },
];

export function aggregateAnomaliesByType(
  anomalyMap: Record<number, AnomalyFindingRead[]>
): Array<{ type: string; label: string; count: number }> {
  const counts: Record<string, number> = {};
  Object.values(anomalyMap).forEach((list) => {
    list.forEach((anm) => {
      counts[anm.anomaly_type] = (counts[anm.anomaly_type] || 0) + 1;
    });
  });
  const labelMap: Record<string, string> = {
    error_burst: "Error Burst",
    repeated_exception: "Repeated Exc.",
    service_degradation: "Degradation",
    critical_outage: "Critical Outage",
  };
  return Object.entries(counts)
    .map(([type, count]) => ({ type, label: labelMap[type] || type.replace(/_/g, " "), count }))
    .sort((a, b) => b.count - a.count);
}

export function aggregateIncidentSeverities(
  incidents: IncidentRead[]
): Array<{ severity: string; count: number }> {
  const order = ["critical", "high", "medium", "low"];
  const counts: Record<string, number> = { critical: 0, high: 0, medium: 0, low: 0 };
  incidents.forEach((inc) => {
    const k = inc.severity.toLowerCase();
    counts[k] = (counts[k] || 0) + 1;
  });
  return order.map((severity) => ({ severity, count: counts[severity] || 0 }));
}

export function aggregateIncidentsByService(
  incidents: IncidentRead[]
): Array<{ service: string; incidents: number; errors: number }> {
  const bySvc: Record<string, { service: string; incidents: number; errors: number }> = {};
  incidents.forEach((inc) => {
    const s = inc.affected_service;
    if (!bySvc[s]) bySvc[s] = { service: s, incidents: 0, errors: 0 };
    bySvc[s].incidents += 1;
    bySvc[s].errors += inc.error_count;
  });
  return Object.values(bySvc).sort((a, b) => b.errors - a.errors);
}

export function getInvestigationState(inc: IncidentRead): "not_investigated" | "investigating" | "investigated" {
  if (inc.analysis_source === "groq") return "investigated";
  if (inc.status === "investigating" || inc.status === "resolved") return "investigated";
  return "not_investigated";
}

export function severityRank(sev: string): number {
  switch (sev.toLowerCase()) {
    case "critical":
      return 0;
    case "high":
      return 1;
    case "medium":
      return 2;
    default:
      return 3;
  }
}
