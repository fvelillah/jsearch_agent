import json
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from sqlalchemy import Boolean, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import declarative_base, relationship

Base = declarative_base()


# --- ENUMS ---
class JobDomain(str, Enum):
    PHYSICAL_AI = "Physical AI"
    MOBILE_ROBOTICS = "Mobile Robotics"
    CONTROL_AUTOMATION = "Control & Automation"
    AGENTIC_AI = "Agentic AI"
    EMBEDDED_MECHATRONICS = "Embedded/Mechatronics"
    OTHER = "Other"


class CompanyTier(str, Enum):
    BIG_TECH = "Big Tech"
    HIGH_GROWTH_STARTUP = "High-Growth Startup"
    INDUSTRIAL_LEADER = "Industrial Leader"
    RESEARCH_LAB = "Research Lab"
    TRADITIONAL = "Traditional"


class SeniorityFit(str, Enum):
    INTERN_STUDENT = "Intern/Student"
    ENTRY_JUNIOR = "Entry/Junior"
    MID_LEVEL = "Mid-Level"
    SENIOR = "Senior"
    MISMATCH = "Mismatch"


class JobStatus(str, Enum):
    NEW = "new"
    SAVED = "saved"
    APPLIED = "applied"
    INTERVIEWING = "interviewing"
    REJECTED = "rejected"


# --- SQLALCHEMY ORM MODELS ---
class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    content_hash = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False, index=True)
    company = Column(String(255), nullable=False, index=True)
    company_tier = Column(String(50), default=CompanyTier.HIGH_GROWTH_STARTUP.value)
    domain_category = Column(String(50), default=JobDomain.PHYSICAL_AI.value)
    location = Column(String(255), default="Europe")
    location_type = Column(String(50), default="Hybrid")  # Remote, Hybrid, Onsite
    country_region = Column(String(100), default="Europe", index=True)
    is_europe = Column(Boolean, default=True, index=True)
    is_internship = Column(Boolean, default=False, index=True)
    url = Column(Text, nullable=False)
    source = Column(String(50), default="ats")  # greenhouse, lever, ashby, web_search, jobspy, direct_url
    description = Column(Text, nullable=False)
    status = Column(String(30), default=JobStatus.NEW.value, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    evaluation = relationship("Evaluation", back_populates="job", uselist=False, cascade="all, delete-orphan")
    cv_tailoring = relationship("CVTailoring", back_populates="job", uselist=False, cascade="all, delete-orphan")


class Evaluation(Base):
    __tablename__ = "evaluations"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    match_score = Column(Integer, default=0, index=True)
    domain_category = Column(String(50), default=JobDomain.PHYSICAL_AI.value)
    seniority_fit = Column(String(50), default=SeniorityFit.ENTRY_JUNIOR.value)
    matched_skills_json = Column(Text, default="[]")
    missing_skills_json = Column(Text, default="[]")
    red_flags_json = Column(Text, default="[]")
    reasoning_summary = Column(Text, nullable=False)
    evaluated_by = Column(String(64), default="gemini")
    created_at = Column(DateTime, default=datetime.utcnow)

    job = relationship("Job", back_populates="evaluation")

    @property
    def matched_skills(self) -> List[str]:
        try:
            return json.loads(self.matched_skills_json or "[]")
        except Exception:
            return []

    @property
    def missing_skills(self) -> List[str]:
        try:
            return json.loads(self.missing_skills_json or "[]")
        except Exception:
            return []

    @property
    def red_flags(self) -> List[str]:
        try:
            return json.loads(self.red_flags_json or "[]")
        except Exception:
            return []


class CVTailoring(Base):
    __tablename__ = "cv_tailoring"

    id = Column(Integer, primary_key=True, autoincrement=True)
    job_id = Column(Integer, ForeignKey("jobs.id", ondelete="CASCADE"), unique=True, nullable=False)
    tailored_summary = Column(Text, nullable=False)
    highlighted_projects_json = Column(Text, default="[]")
    emphasized_skills_json = Column(Text, default="[]")
    cover_letter_snippet = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    job = relationship("Job", back_populates="cv_tailoring")


class ReportLog(Base):
    __tablename__ = "report_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    trigger_type = Column(String(30), default="manual")  # scheduled | manual | chat
    channels_json = Column(Text, default="{}")
    jobs_included = Column(Integer, default=0)
    report_preview = Column(Text, nullable=False)
    status = Column(String(30), default="sent")  # sent | partial | failed | preview_only
    created_at = Column(DateTime, default=datetime.utcnow)


# --- PYDANTIC STRUCTURED OUTPUTS (GEMINI) ---
class JobEvaluation(BaseModel):
    match_score: int = Field(ge=0, le=100, description="Compatibility score 0-100 against candidate CV and profile")
    domain_category: JobDomain = Field(description="Primary engineering domain")
    company_tier: CompanyTier = Field(description="Market tier of the company")
    seniority_fit: SeniorityFit = Field(description="Seniority match with candidate (MSc student / entry robotics engineer)")
    matched_skills: List[str] = Field(default_factory=list, description="Exact matching skills from candidate CV")
    missing_skills: List[str] = Field(default_factory=list, description="Key required skills missing from CV")
    red_flags: List[str] = Field(default_factory=list, description="Blockers such as 8+ years experience or non-EU onsite restrictions")
    reasoning_summary: str = Field(description="Concise 2-3 sentence technical assessment in Spanish")


class CVTailoringOutput(BaseModel):
    target_role: str
    tailored_summary: str
    highlighted_projects: List[Dict[str, str]] = Field(default_factory=list)
    key_skills_to_emphasize: List[str] = Field(default_factory=list)
    recommended_pitch: str
    cover_letter_snippet: str


# --- API DTOs ---
class EvaluationOut(BaseModel):
    match_score: int
    domain_category: str
    seniority_fit: str
    matched_skills: List[str]
    missing_skills: List[str]
    red_flags: List[str]
    reasoning_summary: str
    evaluated_by: str = "gemini"


class CVTailoringOut(BaseModel):
    tailored_summary: str
    highlighted_projects: List[Dict[str, Any]]
    emphasized_skills: List[str]
    cover_letter_snippet: Optional[str] = None


class JobOut(BaseModel):
    id: int
    title: str
    company: str
    company_tier: str
    domain_category: str
    location: str
    location_type: str
    country_region: str
    is_europe: bool
    is_internship: bool
    url: str
    source: str
    description: str
    status: str
    created_at: datetime
    evaluation: Optional[EvaluationOut] = None

    class Config:
        from_attributes = True


class JobDetailOut(JobOut):
    cv_tailoring: Optional[CVTailoringOut] = None


class DashboardStats(BaseModel):
    total_jobs: int
    europe_jobs: int
    high_match_jobs: int
    internship_jobs: int
    saved_or_applied: int
    avg_match_score: float


class StatusUpdateInput(BaseModel):
    status: JobStatus


class GeminiConfigUpdate(BaseModel):
    auth_mode: Optional[str] = None  # "api_key" | "vertex_adc"
    api_key: Optional[str] = None
    model_name: Optional[str] = None
    use_search_grounding: Optional[bool] = None
    cloud_project: Optional[str] = None
    cloud_location: Optional[str] = None


class MessagingConfigUpdate(BaseModel):
    telegram_enabled: Optional[bool] = None
    telegram_bot_token: Optional[str] = None
    telegram_chat_id: Optional[str] = None
    whatsapp_enabled: Optional[bool] = None
    whatsapp_provider: Optional[str] = None  # "callmebot" | "twilio" | "meta"
    whatsapp_callmebot_phone: Optional[str] = None
    whatsapp_callmebot_apikey: Optional[str] = None
    whatsapp_twilio_sid: Optional[str] = None
    whatsapp_twilio_token: Optional[str] = None
    whatsapp_twilio_from: Optional[str] = None
    whatsapp_twilio_to: Optional[str] = None
    whatsapp_meta_phone_id: Optional[str] = None
    whatsapp_meta_token: Optional[str] = None
    whatsapp_meta_to: Optional[str] = None


class SchedulerConfigUpdate(BaseModel):
    enabled: Optional[bool] = None
    time: Optional[str] = None  # "HH:MM"
    timezone: Optional[str] = None
    europe_only: Optional[bool] = None
    min_score: Optional[int] = None
    auto_sweep: Optional[bool] = None


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    active_job_id: Optional[int] = None


class AnalyzeUrlRequest(BaseModel):
    url: str


class WebSearchRequest(BaseModel):
    query: str
    location: str = "Europe"
    max_results: int = 8


class SweepRequest(BaseModel):
    europe_only: bool = True
    include_web_search: bool = True
    max_new_jobs: int = 40
