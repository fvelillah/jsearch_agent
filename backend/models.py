import json
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field
from sqlalchemy import (
    Column,
    DateTime,
    ForeignKey,
    Integer,
    String,
    Text,
)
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
    TRADITIONAL = "Traditional"


class SeniorityFit(str, Enum):
    ENTRY_JUNIOR = "Entry/Junior"
    MID_LEVEL = "Mid-Level"
    SENIOR = "Senior"
    LEAD_PRINCIPAL = "Lead/Principal"
    MISMATCH = "Mismatch"


class JobStatus(str, Enum):
    NEW = "new"
    SAVED = "saved"
    APPLIED = "applied"
    INTERVIEWING = "interviewing"
    REJECTED = "rejected"


# --- SQLALCHEMY MODELS ---
class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    content_hash = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(255), nullable=False, index=True)
    company = Column(String(255), nullable=False, index=True)
    company_tier = Column(String(50), default=CompanyTier.HIGH_GROWTH_STARTUP.value)
    domain_category = Column(String(50), default=JobDomain.PHYSICAL_AI.value)
    location = Column(String(255), default="Remote")
    location_type = Column(String(50), default="Remote")  # Remote, Hybrid, Onsite
    url = Column(Text, nullable=False)
    source = Column(String(50), default="direct")  # greenhouse, lever, ashby, jobspy, custom
    description = Column(Text, nullable=False)
    raw_html = Column(Text, nullable=True)
    status = Column(String(30), default=JobStatus.NEW.value, index=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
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
    created_at = Column(DateTime, default=datetime.utcnow)

    job = relationship("Job", back_populates="evaluation")

    @property
    def matched_skills(self) -> List[str]:
        try:
            return json.loads(self.matched_skills_json or "[]")
        except Exception:
            return []

    @matched_skills.setter
    def matched_skills(self, value: List[str]):
        self.matched_skills_json = json.dumps(value or [])

    @property
    def missing_skills(self) -> List[str]:
        try:
            return json.loads(self.missing_skills_json or "[]")
        except Exception:
            return []

    @missing_skills.setter
    def missing_skills(self, value: List[str]):
        self.missing_skills_json = json.dumps(value or [])

    @property
    def red_flags(self) -> List[str]:
        try:
            return json.loads(self.red_flags_json or "[]")
        except Exception:
            return []

    @red_flags.setter
    def red_flags(self, value: List[str]):
        self.red_flags_json = json.dumps(value or [])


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


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, autoincrement=True)
    session_id = Column(String(64), index=True, default="default")
    role = Column(String(20), nullable=False)  # user, assistant, system, tool
    content = Column(Text, nullable=False)
    metadata_json = Column(Text, default="{}")
    created_at = Column(DateTime, default=datetime.utcnow)


# --- PYDANTIC SCHEMAS (STRUCTURED OUTPUTS & DTOs) ---
class JobEvaluation(BaseModel):
    match_score: int = Field(ge=0, le=100, description="Overall compatibility score from 0 to 100 based strictly on CV and requirements alignment")
    domain_category: JobDomain = Field(description="Primary engineering domain of the position")
    company_tier: CompanyTier = Field(description="Market tier and maturity of the employer")
    seniority_fit: SeniorityFit = Field(description="Seniority alignment with candidate profile")
    matched_skills: List[str] = Field(default_factory=list, description="Technologies and core qualifications the candidate possesses that match this job")
    missing_skills: List[str] = Field(default_factory=list, description="Requirements or skills mentioned in the job that are not clearly demonstrated in candidate's CV")
    red_flags: List[str] = Field(default_factory=list, description="Potential blockers, strict years requirements mismatch, or non-target tech stacks")
    reasoning_summary: str = Field(description="Concise 2-3 sentence technical justification of the score and suitability")


class CVTailoringOutput(BaseModel):
    target_role: str = Field(description="Target job title being tailored for")
    tailored_summary: str = Field(description="Custom professional summary highlighting relevant mechatronics, robotics, or AI competencies")
    highlighted_projects: List[Dict[str, str]] = Field(default_factory=list, description="Selected candidate projects with specific angles and impact metrics to emphasize")
    key_skills_to_emphasize: List[str] = Field(default_factory=list, description="Specific libraries, algorithms, and tools to place prominently")
    recommended_pitch: str = Field(description="Short elevator pitch for recruiters or engineering managers")
    cover_letter_snippet: str = Field(description="Introductory paragraph for cold outreach or cover letter")


class EvaluationOut(BaseModel):
    match_score: int
    domain_category: str
    seniority_fit: str
    matched_skills: List[str]
    missing_skills: List[str]
    red_flags: List[str]
    reasoning_summary: str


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


class StatusUpdateInput(BaseModel):
    status: JobStatus


class ModelConfigResponse(BaseModel):
    active_provider: str
    active_model_name: str
    ollama_online: bool
    ollama_models: List[str]
    api_providers_available: List[str]


class ModelConfigUpdate(BaseModel):
    provider: str
    model_name: Optional[str] = None


class ChatRequest(BaseModel):
    message: str
    session_id: str = "default"
    active_job_id: Optional[int] = None


class AnalyzeUrlRequest(BaseModel):
    url: str


class SweepTriggerResponse(BaseModel):
    status: str
    message: str
    jobs_found: int = 0
    jobs_added: int = 0

