export interface Evaluation {
  match_score: number;
  domain_category: string;
  seniority_fit: string;
  matched_skills: string[];
  missing_skills: string[];
  red_flags: string[];
  reasoning_summary: string;
  evaluated_by: string;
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
  country_region: string;
  is_europe: boolean;
  is_internship: boolean;
  url: string;
  source: string;
  description: string;
  status: "new" | "saved" | "applied" | "interviewing" | "rejected";
  created_at: string;
  evaluation?: Evaluation;
  cv_tailoring?: CVTailoring;
}

export interface DashboardStats {
  total_jobs: number;
  europe_jobs: number;
  high_match_jobs: number;
  internship_jobs: number;
  saved_or_applied: number;
  avg_match_score: number;
}

export interface GeminiConfig {
  provider: string;
  auth_mode: "api_key" | "vertex_adc";
  configured: boolean;
  has_api_key: boolean;
  api_key_masked: string;
  active_model: string;
  available_models: string[];
  use_search_grounding: boolean;
  cloud_project: string;
  cloud_location: string;
}

export interface MessagingConfig {
  telegram: {
    enabled: boolean;
    has_bot_token: boolean;
    bot_token_masked: string;
    chat_id: string;
    configured: boolean;
  };
  whatsapp: {
    enabled: boolean;
    provider: "callmebot" | "twilio" | "meta";
    callmebot_phone: string;
    has_callmebot_apikey: boolean;
    twilio_sid_masked: string;
    has_twilio_token: boolean;
    twilio_from: string;
    twilio_to: string;
    meta_phone_id: string;
    has_meta_token: boolean;
    meta_to: string;
    configured: boolean;
  };
}

export interface SchedulerConfig {
  enabled: boolean;
  time: string;
  timezone: string;
  europe_only: boolean;
  min_score: number;
  auto_sweep: boolean;
  next_run_iso: string | null;
  scheduler_running: boolean;
}

export interface ReportLogItem {
  id: number;
  trigger_type: string;
  status: string;
  jobs_included: number;
  channels: Record<string, any>;
  report_preview: string;
  created_at: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "system";
  content: string;
  timestamp: string;
  modelUsed?: string;
}
