import type {
  HealthResponse,
  IncidentDetailRead,
  IncidentListResponse,
  IncidentRead,
  IncidentStatus,
  AnomalyFindingRead,
  CorrelationFindingRead,
  InvestigationChatMessageRead,
  InvestigationChatResponse,
  InvestigationResponse,
  KnowledgeDocumentDetail,
  KnowledgeDocumentRead,
  KnowledgeListResponse,
  LLMStatusResponse,
  LogFileRead,
  LogListResponse,
  LogUploadResponse,
  OverviewAnalyticsResponse,
} from "../types";

const API_BASE = import.meta.env.VITE_API_BASE_URL?.replace(/\/$/, "") || "";

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function request<T>(path: string, options?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, options);
  if (!response.ok) {
    let detail = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      if (data?.detail) {
        detail = typeof data.detail === "string" ? data.detail : JSON.stringify(data.detail);
      }
    } catch {
      // ignore non-json errors
    }
    throw new ApiError(detail, response.status);
  }
  return (await response.json()) as T;
}

export interface LogQueryParams {
  q?: string;
  level?: string;
  service?: string;
  file_id?: number;
  anomalies_only?: boolean;
  sort?: "timestamp_desc" | "timestamp_asc" | "line_asc";
  page?: number;
  page_size?: number;
}

export const api = {
  getHealth: () => request<HealthResponse>("/api/health"),

  getLLMStatus: (verify = false) =>
    request<LLMStatusResponse>(`/api/llm/status${verify ? "?verify=true" : ""}`),

  getOverviewAnalytics: () => request<OverviewAnalyticsResponse>("/api/analytics/overview"),

  getLogs: (params: LogQueryParams = {}) => {
    const search = new URLSearchParams();
    if (params.q?.trim()) search.set("q", params.q.trim());
    if (params.level && params.level !== "ALL") search.set("level", params.level);
    if (params.service && params.service !== "ALL") search.set("service", params.service);
    if (params.file_id !== undefined) search.set("file_id", String(params.file_id));
    if (params.anomalies_only) search.set("anomalies_only", "true");
    if (params.sort) search.set("sort", params.sort);
    if (params.page) search.set("page", String(params.page));
    if (params.page_size) search.set("page_size", String(params.page_size));
    const qs = search.toString();
    return request<LogListResponse>(`/api/logs${qs ? `?${qs}` : ""}`);
  },

  getLogFiles: () => request<LogFileRead[]>("/api/logs/files"),

  deleteLogFile: (fileId: number) =>
    request<{ message: string }>(`/api/logs/files/${fileId}`, { method: "DELETE" }),

  getServices: () => request<string[]>("/api/logs/services"),

  uploadLogFile: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<LogUploadResponse>("/api/logs/upload", { method: "POST", body: form });
  },

  loadDemoScenario: (scenarioKey: string) =>
    request<LogFileRead>(`/api/logs/demo/${encodeURIComponent(scenarioKey)}`, { method: "POST" }),

  resetDemoDatasets: () =>
    request<{ seeded_files: number; seeded_docs: number }>("/api/logs/demo/reset", { method: "POST" }),

  getIncidents: (params: { q?: string; status?: string; severity?: string; service?: string } = {}) => {
    const search = new URLSearchParams();
    if (params.q?.trim()) search.set("q", params.q.trim());
    if (params.status && params.status !== "all") search.set("status", params.status);
    if (params.severity && params.severity !== "all") search.set("severity", params.severity);
    if (params.service && params.service !== "all") search.set("service", params.service);
    const qs = search.toString();
    return request<IncidentListResponse>(`/api/incidents${qs ? `?${qs}` : ""}`);
  },

  getIncidentDetail: (incidentId: number) =>
    request<IncidentDetailRead>(`/api/incidents/${incidentId}`),

  updateIncidentStatus: (incidentId: number, status: IncidentStatus) =>
    request<IncidentRead>(`/api/incidents/${incidentId}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ status }),
    }),

  analyzeIncident: (incidentId: number, force = false) =>
    request<InvestigationResponse>(`/api/incidents/${incidentId}/analyze${force ? "?force=true" : ""}`, {
      method: "POST",
    }),

  getIncidentAnalysis: (incidentId: number) =>
    request<InvestigationResponse>(`/api/incidents/${incidentId}/analysis`),

  getIncidentAnomalies: (incidentId: number) =>
    request<AnomalyFindingRead[]>(`/api/incidents/${incidentId}/anomalies`),

  getIncidentCorrelations: (incidentId: number) =>
    request<CorrelationFindingRead[]>(`/api/incidents/${incidentId}/correlations`),

  getIncidentChat: (incidentId: number) =>
    request<InvestigationChatMessageRead[]>(`/api/incidents/${incidentId}/chat`),

  sendIncidentChat: (incidentId: number, question: string) =>
    request<InvestigationChatResponse>(`/api/incidents/${incidentId}/chat`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question }),
    }),

  getKnowledge: (params: { q?: string; category?: string } = {}) => {
    const search = new URLSearchParams();
    if (params.q?.trim()) search.set("q", params.q.trim());
    if (params.category && params.category !== "all") search.set("category", params.category);
    const qs = search.toString();
    return request<KnowledgeListResponse>(`/api/knowledge${qs ? `?${qs}` : ""}`);
  },

  getKnowledgeDetail: (docId: number) =>
    request<KnowledgeDocumentDetail>(`/api/knowledge/${docId}`),

  uploadKnowledgeDoc: (file: File, meta: { title?: string; category?: string; tags?: string }) => {
    const form = new FormData();
    form.append("file", file);
    if (meta.title?.trim()) form.append("title", meta.title.trim());
    if (meta.category?.trim()) form.append("category", meta.category.trim());
    if (meta.tags?.trim()) form.append("tags", meta.tags.trim());
    return request<KnowledgeDocumentRead>("/api/knowledge/upload", { method: "POST", body: form });
  },

  createKnowledgeDoc: (payload: {
    title: string;
    category: string;
    tags: string[];
    content: string;
    content_type?: string;
  }) =>
    request<KnowledgeDocumentRead>("/api/knowledge", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  deleteKnowledgeDoc: (docId: number) =>
    request<{ message: string }>(`/api/knowledge/${docId}`, { method: "DELETE" }),
};
