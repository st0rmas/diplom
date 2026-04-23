import type {
  ChatResponse,
  Collection,
  DocumentItem,
  HealthResponse,
  IngestionJob,
  PortServiceItem,
  SearchResponse,
  ServiceWorkflowResponse,
} from "./types";

const API_BASE = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";

async function handleResponse<T>(response: Response): Promise<T> {
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail ?? "Request failed");
  }
  return response.json() as Promise<T>;
}

export async function getHealth(): Promise<HealthResponse> {
  return handleResponse<HealthResponse>(await fetch(`${API_BASE}/health`));
}

export async function getCollections(): Promise<Collection[]> {
  return handleResponse<Collection[]>(await fetch(`${API_BASE}/collections`));
}

export async function createCollection(payload: { name: string; description: string }): Promise<Collection> {
  return handleResponse<Collection>(
    await fetch(`${API_BASE}/collections`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  );
}

export async function deleteCollection(collectionId: number): Promise<void> {
  const response = await fetch(`${API_BASE}/collections/${collectionId}`, {
    method: "DELETE",
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail ?? "Не удалось удалить коллекцию");
  }
}

export async function getDocuments(collectionId?: number): Promise<DocumentItem[]> {
  const search = collectionId ? `?collection_id=${collectionId}` : "";
  return handleResponse<DocumentItem[]>(await fetch(`${API_BASE}/documents${search}`));
}

export async function uploadDocuments(collectionId: number, files: File[]): Promise<DocumentItem[]> {
  const formData = new FormData();
  formData.append("collection_id", String(collectionId));
  files.forEach((file) => formData.append("files", file));

  const response = await handleResponse<{ documents: DocumentItem[]; jobs: IngestionJob[] }>(
    await fetch(`${API_BASE}/documents/upload`, {
      method: "POST",
      body: formData,
    }),
  );
  return response.documents;
}

export async function uploadDocumentsWithJobs(collectionId: number, files: File[]): Promise<{
  documents: DocumentItem[];
  jobs: IngestionJob[];
}> {
  const formData = new FormData();
  formData.append("collection_id", String(collectionId));
  files.forEach((file) => formData.append("files", file));

  return handleResponse<{ documents: DocumentItem[]; jobs: IngestionJob[] }>(
    await fetch(`${API_BASE}/documents/upload`, {
      method: "POST",
      body: formData,
    }),
  );
}

export async function getIngestionJobs(collectionId?: number): Promise<IngestionJob[]> {
  const search = collectionId ? `?collection_id=${collectionId}` : "";
  return handleResponse<IngestionJob[]>(await fetch(`${API_BASE}/ingestion-jobs${search}`));
}

export async function getPortServices(): Promise<PortServiceItem[]> {
  return handleResponse<PortServiceItem[]>(await fetch(`${API_BASE}/port-ops/services`));
}

export async function getServiceWorkflow(): Promise<ServiceWorkflowResponse> {
  return handleResponse<ServiceWorkflowResponse>(await fetch(`${API_BASE}/port-ops/service-workflow`));
}

export async function askQuestion(payload: {
  question: string;
  collection_id?: number | null;
  assistant_mode?: string;
  allow_tools?: boolean;
  allow_rag?: boolean;
  top_k?: number;
  use_rerank?: boolean;
}): Promise<ChatResponse> {
  return handleResponse<ChatResponse>(
    await fetch(`${API_BASE}/chat/query`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  );
}

export async function semanticSearch(payload: {
  query: string;
  collection_id: number;
  top_k?: number;
}): Promise<SearchResponse> {
  return handleResponse<SearchResponse>(
    await fetch(`${API_BASE}/search/query`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  );
}
