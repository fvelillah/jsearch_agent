import {
  DashboardStats,
  GeminiConfig,
  Job,
  MessagingConfig,
  ReportLogItem,
  SchedulerConfig,
} from "../types";

const API = "/api";

export async function fetchStats(): Promise<DashboardStats> {
  const res = await fetch(`${API}/stats`);
  if (!res.ok) throw new Error("No se pudieron cargar estadísticas");
  return res.json();
}

export async function fetchJobs(params: {
  search?: string;
  min_score?: number;
  domain?: string;
  company_tier?: string;
  location_type?: string;
  status?: string;
  europe_only?: boolean;
  internships_only?: boolean;
  limit?: number;
} = {}): Promise<Job[]> {
  const q = new URLSearchParams();
  if (params.search) q.append("search", params.search);
  if (params.min_score !== undefined) q.append("min_score", String(params.min_score));
  if (params.domain && params.domain !== "All") q.append("domain", params.domain);
  if (params.company_tier && params.company_tier !== "All") q.append("company_tier", params.company_tier);
  if (params.location_type && params.location_type !== "All") q.append("location_type", params.location_type);
  if (params.status && params.status !== "All") q.append("status", params.status);
  if (params.europe_only) q.append("europe_only", "true");
  if (params.internships_only) q.append("internships_only", "true");
  if (params.limit) q.append("limit", String(params.limit));

  const res = await fetch(`${API}/jobs?${q.toString()}`);
  if (!res.ok) throw new Error("Error cargando ofertas");
  return res.json();
}

export async function updateJobStatus(jobId: number, status: string): Promise<void> {
  const res = await fetch(`${API}/jobs/${jobId}/status`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ status }),
  });
  if (!res.ok) throw new Error("Error actualizando estado");
}

export async function triggerSweep(options?: {
  europe_only?: boolean;
  include_web_search?: boolean;
  max_new_jobs?: number;
}): Promise<{ status: string; message: string; jobs_found: number; jobs_added: number; europe_added?: number }> {
  const res = await fetch(`${API}/jobs/sweep`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(options || { europe_only: false, include_web_search: true, max_new_jobs: 35 }),
  });
  if (!res.ok) throw new Error("Error ejecutando barrido");
  return res.json();
}

export async function runLiveWebSearch(query: string, location = "Europe", maxResults = 6): Promise<{ message: string; result: string }> {
  const res = await fetch(`${API}/jobs/web-search`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, location, max_results: maxResults }),
  });
  if (!res.ok) throw new Error("Error en búsqueda web");
  return res.json();
}

export async function analyzeJobUrl(url: string): Promise<{ message: string; result: string }> {
  const res = await fetch(`${API}/jobs/analyze-url`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ url }),
  });
  if (!res.ok) throw new Error("Error analizando URL");
  return res.json();
}

export async function tailorCV(jobId: number): Promise<{ message: string; result: string }> {
  const res = await fetch(`${API}/jobs/${jobId}/tailor-cv`, { method: "POST" });
  if (!res.ok) throw new Error("Error generando adaptación de CV");
  return res.json();
}

// --- GEMINI CONFIG ---
export async function fetchGeminiConfig(): Promise<GeminiConfig> {
  const res = await fetch(`${API}/config/gemini`);
  if (!res.ok) throw new Error("Error cargando config de Gemini");
  return res.json();
}

export async function updateGeminiConfig(payload: Record<string, any>): Promise<GeminiConfig> {
  const res = await fetch(`${API}/config/gemini`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Error guardando config de Gemini");
  const data = await res.json();
  return data.config;
}

export async function testGeminiConnection(): Promise<{ ok: boolean; model: string; latency_ms?: number; response?: string; error?: string }> {
  const res = await fetch(`${API}/config/gemini/test`, { method: "POST" });
  if (!res.ok) throw new Error("Error probando Gemini");
  return res.json();
}

// --- TELEGRAM & WHATSAPP ---
export async function fetchMessagingConfig(): Promise<MessagingConfig> {
  const res = await fetch(`${API}/config/messaging`);
  if (!res.ok) throw new Error("Error cargando config de mensajería");
  return res.json();
}

export async function updateMessagingConfig(payload: Record<string, any>): Promise<MessagingConfig> {
  const res = await fetch(`${API}/config/messaging`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Error guardando config de mensajería");
  const data = await res.json();
  return data.config;
}

export async function detectTelegramChatId(botToken?: string): Promise<{ ok: boolean; chat_id?: string; user?: string; error?: string }> {
  const q = botToken ? `?bot_token=${encodeURIComponent(botToken)}` : "";
  const res = await fetch(`${API}/config/messaging/telegram/detect-chat-id${q}`, { method: "POST" });
  return res.json();
}

export async function testMessagingChannel(channel: "telegram" | "whatsapp"): Promise<{ ok: boolean; error?: string }> {
  const res = await fetch(`${API}/config/messaging/test/${channel}`, { method: "POST" });
  return res.json();
}

// --- DAILY REPORT SCHEDULER ---
export async function fetchSchedulerConfig(): Promise<SchedulerConfig> {
  const res = await fetch(`${API}/config/scheduler`);
  if (!res.ok) throw new Error("Error cargando programación");
  return res.json();
}

export async function updateSchedulerConfig(payload: Record<string, any>): Promise<SchedulerConfig> {
  const res = await fetch(`${API}/config/scheduler`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error("Error guardando programación");
  const data = await res.json();
  return data.config;
}

export async function fetchReportPreview(europeOnly?: boolean, minScore?: number): Promise<{ jobs_included: number; report_preview: string }> {
  const q = new URLSearchParams();
  if (europeOnly !== undefined) q.append("europe_only", String(europeOnly));
  if (minScore !== undefined) q.append("min_score", String(minScore));
  const res = await fetch(`${API}/reports/preview?${q.toString()}`);
  if (!res.ok) throw new Error("Error cargando vista previa");
  return res.json();
}

export async function sendReportNow(runSweepFirst = false): Promise<{ status: string; jobs_included: number; channels: Record<string, any>; report_preview: string }> {
  const res = await fetch(`${API}/reports/send-now?run_sweep_first=${runSweepFirst}`, { method: "POST" });
  if (!res.ok) throw new Error("Error enviando reporte");
  return res.json();
}

export async function fetchReportHistory(): Promise<ReportLogItem[]> {
  const res = await fetch(`${API}/reports/history`);
  if (!res.ok) throw new Error("Error cargando historial");
  return res.json();
}

// --- SSE CHAT ---
export function streamAgentChat(
  message: string,
  activeJobId: number | null,
  onEvent: (event: any) => void,
  onError: (err: any) => void,
  onComplete: () => void
): () => void {
  const q = new URLSearchParams({ message });
  if (activeJobId) q.append("active_job_id", String(activeJobId));

  const es = new EventSource(`${API}/chat/stream?${q.toString()}`);
  es.onmessage = (e) => {
    try {
      const data = JSON.parse(e.data);
      onEvent(data);
      if (data.type === "done") {
        es.close();
        onComplete();
      }
    } catch (err) {
      console.error("SSE parse error:", err);
    }
  };
  es.onerror = (err) => {
    onError(err);
    es.close();
    onComplete();
  };
  return () => es.close();
}
