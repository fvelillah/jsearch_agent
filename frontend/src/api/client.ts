import { Job, ModelConfig } from "../types";

const API_BASE = "/api";

export async function fetchJobs(filters: {
  search?: string;
  min_score?: number;
  domain?: string;
  company_tier?: string;
  location_type?: string;
  status?: string;
  limit?: number;
  offset?: number;
} = {}): Promise<Job[]> {
  const query = new URLSearchParams();
  if (filters.search) query.append("search", filters.search);
  if (filters.min_score !== undefined) query.append("min_score", filters.min_score.toString());
  if (filters.domain && filters.domain !== "All") query.append("domain", filters.domain);
  if (filters.company_tier && filters.company_tier !== "All") query.append("company_tier", filters.company_tier);
  if (filters.location_type && filters.location_type !== "All") query.append("location_type", filters.location_type);
  if (filters.status && filters.status !== "All") query.append("status", filters.status);
  if (filters.limit) query.append("limit", filters.limit.toString());
  if (filters.offset) query.append("offset", filters.offset.toString());

  const res = await fetch(`${API_BASE}/jobs?${query.toString()}`);
  if (!res.ok) throw new Error("Failed to fetch jobs");
  return res.json();
}

export async function fetchJobDetail(jobId: number): Promise<Job> {
  const res = await fetch(`${API_BASE}/jobs/${jobId}`);
  if (!res.ok) throw new Error("Failed to fetch job detail");
  return res.json();
}

export async function updateJobStatus(jobId: number, status: string): Promise<void> {
  const res = await fetch(`${API_BASE}/jobs/${jobId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
  if (!res.ok) throw new Error("Failed to update status");
}

export async function fetchModelConfig(): Promise<ModelConfig> {
  const res = await fetch(`${API_BASE}/config/models`);
  if (!res.ok) throw new Error("Failed to fetch model configuration");
  return res.json();
}

export async function updateModelConfig(provider: string, model_name?: string): Promise<ModelConfig> {
  const res = await fetch(`${API_BASE}/config/models`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ provider, model_name }),
  });
  if (!res.ok) throw new Error("Failed to update model configuration");
  const data = await res.json();
  return data.config;
}

export async function triggerSweep(): Promise<{ message: string; jobs_found: number; jobs_added: number }> {
  const res = await fetch(`${API_BASE}/jobs/trigger-sweep`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to trigger sweep");
  return res.json();
}

export async function analyzeJobUrl(url: string): Promise<{ message: string; result: string }> {
  const res = await fetch(`${API_BASE}/jobs/analyze-url`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!res.ok) throw new Error("Failed to analyze job URL");
  return res.json();
}

export async function tailorCV(jobId: number): Promise<{ message: string; result: string }> {
  const res = await fetch(`${API_BASE}/jobs/${jobId}/tailor-cv`, {
    method: "POST",
  });
  if (!res.ok) throw new Error("Failed to tailor CV");
  return res.json();
}

export function streamChat(
  message: string,
  activeJobId: number | null,
  onEvent: (event: any) => void,
  onError: (error: any) => void,
  onComplete: () => void
): () => void {
  const query = new URLSearchParams({ message });
  if (activeJobId) query.append("active_job_id", activeJobId.toString());

  const eventSource = new EventSource(`${API_BASE}/chat/stream?${query.toString()}`);

  eventSource.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data);
      onEvent(data);
      if (data.type === "done") {
        eventSource.close();
        onComplete();
      }
    } catch (err) {
      console.error("Error parsing SSE event:", err);
    }
  };

  eventSource.onerror = (err) => {
    console.error("SSE Error:", err);
    onError(err);
    eventSource.close();
    onComplete();
  };

  return () => {
    eventSource.close();
  };
}

