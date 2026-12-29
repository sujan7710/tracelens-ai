export type LogLevel = "DEBUG" | "INFO" | "WARNING" | "ERROR" | "CRITICAL";
export type IncidentStatus = "open" | "investigating" | "resolved";
export type IncidentSeverity = "low" | "medium" | "high" | "critical";
export type PageKey = "overview" | "logs" | "incidents" | "knowledge" | "settings";

export interface HealthResponse {
  status: string;
  service: string;
  version: string;
  environment: string;
  database: string;
  timestamp: string;
  counts: {
    files: number;
    logs: number;
    incidents: number;
    knowledge_docs: number;
  };
  llm_provider: string;
  llm_configured: boolean;
  llm_model: string;
  max_upload_size_mb: number;
  ephemeral_storage?: boolean;
  demo_protect_destructive?: boolean;
  version_note?: string;
}

export interface LLMStatusResponse {
  provider: string;
  model: string;
  api_key_status: "configured" | "not_configured";
  available: boolean;
  mode: "groq" | "deterministic_fallback";
  verified: boolean;
  model_found: boolean | null;
  available_models_sample: string[];
  message: string;
  error_type: string | null;
  fallback_enabled: boolean;
}

export interface LogFileRead {
  id: number;
  filename: string;
  file_format: string;
  file_size: number;
  total_lines: number;
  parsed_count: number;
  malformed_count: number;
  error_count: number;
  warning_count: number;
  source_type: string;
  scenario_key: string | null;
  uploaded_at: string;
}

export interface LogEntryRead {
  id: number;
  evidence_id: string;
  log_file_id: number;
  filename: string | null;
  line_number: number;
  timestamp: string | null;
  timestamp_raw: string | null;
  level: LogLevel;
  level_raw: string | null;
  service: string;
  message: string;
  exception_details: string | null;
  correlation_id: string | null;
  raw_content: string;
  parse_status: "parsed" | "partial" | "malformed";
  is_anomaly: boolean;
  anomaly_reason: string | null;
  extra_metadata: string | null;
  created_at: string;
}

export interface LogListResponse {
  items: LogEntryRead[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
}

export interface LogUploadResponse {
  file: LogFileRead;
  anomalies_detected: number;
  incidents_created: number;
  message: string;
}

export interface IncidentRead {
  id: number;
  title: string;
  severity: IncidentSeverity;
  status: IncidentStatus;
  affected_service: string;
  summary: string;
  root_cause_hint: string | null;
  analysis_source: string;
  correlation_key: string | null;
  log_count: number;
  error_count: number;
  started_at: string | null;
  ended_at: string | null;
  created_at: string;
  updated_at: string;
  evidence_count: number;
}

export interface IncidentEvidenceRead {
  id: number;
  log_entry_id: number;
  evidence_id: string;
  relevance_note: string | null;
  timestamp: string | null;
  level: LogLevel | null;
  service: string | null;
  message: string | null;
  exception_details: string | null;
  correlation_id: string | null;
}

export interface RelatedKnowledgeHit {
  id: number;
  title: string;
  category: string;
  tags: string[];
  score: number;
  snippet: string;
}

export interface IncidentDetailRead extends IncidentRead {
  evidence: IncidentEvidenceRead[];
  related_knowledge: RelatedKnowledgeHit[];
}

export interface IncidentListResponse {
  items: IncidentRead[];
  total: number;
}

export interface ErrorTrendPoint {
  bucket: string;
  errors: number;
  warnings: number;
  info: number;
  total: number;
}

export interface SeveritySlice {
  level: string;
  count: number;
}

export interface ServiceActivityItem {
  service: string;
  total: number;
  errors: number;
  warnings: number;
  anomalies: number;
}

export interface OverviewAnalyticsResponse {
  logs_processed: number;
  errors_count: number;
  critical_count: number;
  warnings_count: number;
  info_count: number;
  debug_count: number;
  anomalies_count: number;
  malformed_count: number;
  files_count: number;
  incidents_count: number;
  open_incidents_count: number;
  knowledge_docs_count: number;
  error_trend: ErrorTrendPoint[];
  severity_distribution: SeveritySlice[];
  service_activity: ServiceActivityItem[];
  recent_incidents: IncidentRead[];
}

export interface KnowledgeDocumentRead {
  id: number;
  title: string;
  category: string;
  filename: string | null;
  tags: string[];
  content_type: string;
  file_size: number;
  source_type: string;
  preview: string;
  score: number | null;
  created_at: string;
  updated_at: string;
}

export interface KnowledgeDocumentDetail extends KnowledgeDocumentRead {
  content: string;
}

export interface KnowledgeListResponse {
  items: KnowledgeDocumentRead[];
  total: number;
}

export interface ProbableRootCause {
  cause: string;
  confidence: number;
  reasoning: string;
  evidence_ids: string[];
}

export interface SupportingEvidenceRef {
  evidence_id: string;
  explanation: string;
}

export interface KnowledgeSourceRef {
  document_id: number | null;
  title: string;
  category: string;
  chunk_index: number;
  score: number;
  excerpt: string;
  score_note: string;
}

export interface StructuredRCAReport {
  incident_title: string;
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  summary: string;
  probable_root_causes: ProbableRootCause[];
  supporting_evidence: SupportingEvidenceRef[];
  related_events: string[];
  recommended_actions: string[];
  preventive_measures: string[];
  knowledge_sources: KnowledgeSourceRef[];
  limitations: string[];
}

export interface AnomalyFindingRead {
  anomaly_id: string;
  anomaly_type: string;
  severity: "LOW" | "MEDIUM" | "HIGH" | "CRITICAL";
  affected_service: string;
  time_window_start: string | null;
  time_window_end: string | null;
  explanation: string;
  evidence_ids: string[];
  detection_method: string;
  metrics: Record<string, unknown>;
}

export interface CorrelationTimelineItem {
  evidence_id: string;
  timestamp: string | null;
  service: string;
  level: string;
  message: string;
  correlation_id: string | null;
}

export interface CorrelationFindingRead {
  correlation_id: string;
  correlation_type: string;
  affected_services: string[];
  evidence_ids: string[];
  timeline: CorrelationTimelineItem[];
  explanation: string;
  correlation_strength: number;
  observed_facts: string[];
  inferred_relationships: string[];
}

export interface InvestigationResponse {
  id: number;
  incident_id: number;
  analysis_source: "groq" | "deterministic_fallback" | string;
  model_used: string | null;
  fallback_reason: string | null;
  verified_evidence_count: number;
  rejected_evidence_ids: string[];
  report: StructuredRCAReport;
  anomalies: AnomalyFindingRead[];
  correlations: CorrelationFindingRead[];
  created_at: string;
}

export interface InvestigationChatMessageRead {
  id: number;
  incident_id: number;
  role: "user" | "assistant" | string;
  content: string;
  evidence_ids: string[];
  analysis_source: string | null;
  model_used: string | null;
  created_at: string;
}

export interface InvestigationChatResponse {
  user_message: InvestigationChatMessageRead;
  assistant_message: InvestigationChatMessageRead;
  history: InvestigationChatMessageRead[];
}
