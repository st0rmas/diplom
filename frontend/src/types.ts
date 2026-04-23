export type Collection = {
  id: number;
  name: string;
  description: string | null;
  created_at: string;
  document_count: number;
};

export type DocumentStatus = "uploaded" | "processing" | "indexed" | "failed";

export type DocumentItem = {
  id: number;
  collection_id: number;
  filename: string;
  original_name: string;
  mime_type: string;
  status: DocumentStatus;
  chunks_count: number;
  error_message: string | null;
   content_hash: string | null;
  created_at: string;
};

export type IngestionJobStatus = "pending" | "running" | "completed" | "failed";

export type IngestionJob = {
  id: number;
  collection_id: number;
  document_id: number;
  status: IngestionJobStatus;
  stage: string;
  progress: number;
  message: string | null;
  created_at: string;
  started_at: string | null;
  finished_at: string | null;
};

export type SourceItem = {
  document_id: number;
  filename: string;
  page: number | null;
  section: string | null;
  chunk_text: string;
  score: number;
};

export type RetrievalDebug = {
  fetch_k: number;
  returned_k: number;
  rerank_mode: string;
  scores: number[];
  enough_context: boolean;
  dense_candidates: number;
  lexical_hits: number;
  fusion_mode: string;
  coverage: number;
  context_preview: string[];
  note: string | null;
};

export type PlannerOutput = {
  route: string;
  intent: string;
  entities: Array<{ type: string; value: string }>;
  arguments: Record<string, unknown>;
  confidence: number;
  fallback_policy: string;
  reason: string | null;
};

export type RouteDebug = {
  route: string;
  reason: string | null;
  confidence: number;
  planner_output: PlannerOutput | null;
  pre_router: string | null;
};

export type ToolDebug = {
  used: boolean;
  tool_name: string | null;
  operation: string | null;
  note: string | null;
  llm_used: boolean;
  llm_input_preview: string[];
  resolver_candidates: string[];
  tool_trace: string[];
  fallback_used: boolean;
};

export type ChatResponse = {
  answer: string;
  sources: SourceItem[];
  retrieval_debug: RetrievalDebug;
  tool_debug?: ToolDebug | null;
  route_debug: RouteDebug;
  clarification_needed: boolean;
  clarification_options: string[];
};

export type SearchResponse = {
  query: string;
  results: SourceItem[];
  retrieval_debug: RetrievalDebug;
};

export type HealthResponse = {
  status: string;
  services: Record<string, { ok: boolean; status_code?: number; error?: string }>;
};

export type PortServiceItem = {
  id: number;
  number: string;
  name: string;
  serviceTypeName: string;
  status: string;
  tariffName: string | null;
  employeeName: string | null;
  vesselName: string | null;
  description: string | null;
  createdAt: string;
  updatedAt: string | null;
};

export type ServiceWorkflowResponse = {
  statuses: string[];
  transitions: Array<{
    from: string;
    to: string[];
  }>;
};
