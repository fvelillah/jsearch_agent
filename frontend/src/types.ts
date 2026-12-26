export interface Evaluation {
  match_score: number;
  domain_category: string;
  seniority_fit: string;
  matched_skills: string[];
  missing_skills: string[];
  red_flags: string[];
  reasoning_summary: string;
}

export interface CVTailoring {
  tailored_summary: string;
  highlighted_projects: Array<{ name: string; angle: string }>;
  emphasized_skills: string[];
  cover_letter_snippet?: string;
}

export interface Job {
  id: number;
  title: string;
  company: string;
  company_tier: string;
  domain_category: string;
  location: string;
  location_type: string;
  url: string;
  source: string;
  description: string;
  status: "new" | "saved" | "applied" | "interviewing" | "rejected";
  created_at: string;
  evaluation?: Evaluation;
  cv_tailoring?: CVTailoring;
}

export interface ModelConfig {
  active_provider: "local" | "api" | "hybrid";
  active_model_name: string;
  ollama_online: boolean;
  ollama_models: string[];
  api_providers_available: string[];
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string;
  toolEvent?: {
    tool: string;
    input?: string;
    output?: string;
    status: "running" | "completed";
  };
  jobCard?: {
    id?: number;
    title: string;
    company: string;
    score?: number;
    url?: string;
  };
}

