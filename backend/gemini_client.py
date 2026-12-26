import json
import logging
import os
import re
import time
from typing import Any, Dict, List, Optional, Tuple
import httpx
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_google_genai import ChatGoogleGenerativeAI
from backend.config import mask_secret, save_runtime_overrides, settings
from backend.models import (
    CompanyTier,
    CVTailoringOutput,
    JobDomain,
    JobEvaluation,
    SeniorityFit,
)

logger = logging.getLogger(__name__)

# Curated fallback order of active Google Gemini models (fastest & most reliable first)
RECOMMENDED_GEMINI_MODELS = [
    "gemini-3.1-flash-lite",
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
    "gemini-3.1-pro-preview",
    "gemini-flash-latest",
]


def extract_text_content(content: Any) -> str:
    """
    Safely extracts plain text from LangChain AIMessage / chunk content,
    handling both str and Google GenAI v4+ list-of-blocks formats:
    [{'type': 'text', 'text': '...', 'extras': {...}}]
    """
    if content is None:
        return ""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts: List[str] = []
        for item in content:
            if isinstance(item, str):
                parts.append(item)
            elif isinstance(item, dict):
                if item.get("type") == "text" and item.get("text"):
                    parts.append(str(item["text"]))
                elif "text" in item and isinstance(item["text"], str):
                    parts.append(item["text"])
        return "".join(parts)
    return str(content)


class GeminiService:
    """
    Google Gemini-only LLM manager.
    Supports:
      1) Google AI Studio API Key (from .env, environment, or Dashboard UI)
      2) Google Cloud Vertex AI / Application Default Credentials (ADC)
    No local models (Ollama) or third-party non-Google providers.
    """

    def __init__(self) -> None:
        self._cached_models: List[str] = []
        self._models_cached_at: float = 0.0

    @property
    def auth_mode(self) -> str:
        return settings.GEMINI_AUTH_MODE or "api_key"

    @property
    def api_key(self) -> Optional[str]:
        return settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

    @property
    def active_model(self) -> str:
        return settings.GEMINI_MODEL or "gemini-3.1-flash-lite"

    def is_configured(self) -> bool:
        if self.auth_mode == "vertex_adc":
            return bool(settings.GOOGLE_CLOUD_PROJECT)
        return bool(self.api_key)

    def update_config(
        self,
        auth_mode: Optional[str] = None,
        api_key: Optional[str] = None,
        model_name: Optional[str] = None,
        use_search_grounding: Optional[bool] = None,
        cloud_project: Optional[str] = None,
        cloud_location: Optional[str] = None,
    ) -> Dict[str, Any]:
        updates: Dict[str, Any] = {}
        if auth_mode in ("api_key", "vertex_adc"):
            updates["GEMINI_AUTH_MODE"] = auth_mode
        if api_key is not None and api_key.strip() != "":
            updates["GEMINI_API_KEY"] = api_key.strip()
            self._cached_models = []  # Force model list refresh
        if model_name and model_name.strip():
            updates["GEMINI_MODEL"] = model_name.strip()
        if use_search_grounding is not None:
            updates["GEMINI_USE_SEARCH_GROUNDING"] = bool(use_search_grounding)
        if cloud_project is not None:
            updates["GOOGLE_CLOUD_PROJECT"] = cloud_project.strip()
        if cloud_location is not None and cloud_location.strip():
            updates["GOOGLE_CLOUD_LOCATION"] = cloud_location.strip()

        if updates:
            save_runtime_overrides(updates)
        return self.get_status()

    def list_available_models(self, force_refresh: bool = False) -> List[str]:
        """Dynamically queries Google's Generative Language API for active Gemini text models."""
        now = time.time()
        if not force_refresh and self._cached_models and (now - self._models_cached_at < 300):
            return self._cached_models

        key = self.api_key
        if not key or self.auth_mode != "api_key":
            return list(RECOMMENDED_GEMINI_MODELS)

        try:
            res = httpx.get(
                f"https://generativelanguage.googleapis.com/v1beta/models?key={key}",
                timeout=6.0,
            )
            if res.status_code == 200:
                raw_models = res.json().get("models", [])
                filtered: List[str] = []
                skip_tokens = ("tts", "image", "embedding", "transcribe", "lyria", "banana", "computer-use", "2.5-flash")
                for m in raw_models:
                    name = str(m.get("name", "")).replace("models/", "")
                    methods = m.get("supportedGenerationMethods", [])
                    if "generateContent" not in methods:
                        continue
                    if not name.startswith("gemini-"):
                        continue
                    if any(tok in name.lower() for tok in skip_tokens):
                        continue
                    filtered.append(name)

                # Prioritize recommended models at the top
                ordered: List[str] = []
                for rec in RECOMMENDED_GEMINI_MODELS:
                    if rec in filtered and rec not in ordered:
                        ordered.append(rec)
                for m in filtered:
                    if m not in ordered:
                        ordered.append(m)

                if ordered:
                    self._cached_models = ordered[:15]
                    self._models_cached_at = now
                    return self._cached_models
        except Exception as e:
            logger.warning(f"Could not fetch live Gemini model list: {e}")

        return list(RECOMMENDED_GEMINI_MODELS)

    def get_status(self) -> Dict[str, Any]:
        models = self.list_available_models()
        return {
            "provider": "google_gemini",
            "auth_mode": self.auth_mode,
            "configured": self.is_configured(),
            "has_api_key": bool(self.api_key),
            "api_key_masked": mask_secret(self.api_key),
            "active_model": self.active_model,
            "available_models": models,
            "use_search_grounding": bool(settings.GEMINI_USE_SEARCH_GROUNDING),
            "cloud_project": settings.GOOGLE_CLOUD_PROJECT or "",
            "cloud_location": settings.GOOGLE_CLOUD_LOCATION or "europe-west1",
        }

    def get_chat_model(self, temperature: float = 0.2, model_override: Optional[str] = None) -> Optional[ChatGoogleGenerativeAI]:
        model_name = model_override or self.active_model

        if self.auth_mode == "vertex_adc":
            if not settings.GOOGLE_CLOUD_PROJECT:
                return None
            try:
                return ChatGoogleGenerativeAI(
                    model=model_name,
                    vertexai=True,
                    project=settings.GOOGLE_CLOUD_PROJECT,
                    location=settings.GOOGLE_CLOUD_LOCATION or "europe-west1",
                    temperature=temperature,
                )
            except Exception as e:
                logger.error(f"Error creating Vertex AI Gemini chat model: {e}")
                return None

        key = self.api_key
        if not key:
            return None

        try:
            return ChatGoogleGenerativeAI(
                model=model_name,
                google_api_key=key,
                temperature=temperature,
            )
        except Exception as e:
            logger.error(f"Error creating Gemini chat model '{model_name}': {e}")
            return None

    def get_genai_sdk_client(self):
        """Returns native google-genai Client for Search Grounding or fast direct calls."""
        from google import genai
        if self.auth_mode == "vertex_adc" and settings.GOOGLE_CLOUD_PROJECT:
            return genai.Client(
                vertexai=True,
                project=settings.GOOGLE_CLOUD_PROJECT,
                location=settings.GOOGLE_CLOUD_LOCATION or "europe-west1",
            )
        if not self.api_key:
            return None
        return genai.Client(api_key=self.api_key)

    def test_connection(self, model_override: Optional[str] = None) -> Dict[str, Any]:
        """Tests live connectivity against Google Gemini API and measures latency."""
        model_name = model_override or self.active_model
        client = self.get_genai_sdk_client()
        if not client:
            return {
                "ok": False,
                "model": model_name,
                "error": "No se ha configurado una API Key de Google Gemini ni credenciales Vertex AI.",
            }

        t0 = time.time()
        try:
            res = client.models.generate_content(
                model=model_name,
                contents="Reply with exactly one word: CONNECTED",
            )
            latency_ms = int((time.time() - t0) * 1000)
            return {
                "ok": True,
                "model": model_name,
                "latency_ms": latency_ms,
                "response": (res.text or "CONNECTED").strip()[:80],
            }
        except Exception as e:
            return {
                "ok": False,
                "model": model_name,
                "error": str(e)[:300],
            }

    def generate_text(self, prompt: str, system_instruction: Optional[str] = None, temperature: float = 0.2) -> str:
        """
        Robust text generation with automatic fallback across available Gemini models
        if the primary model hits transient 503/429/404 errors.
        """
        candidates = [self.active_model] + [m for m in RECOMMENDED_GEMINI_MODELS if m != self.active_model]
        last_err = None

        for model_name in candidates[:3]:
            llm = self.get_chat_model(temperature=temperature, model_override=model_name)
            if not llm:
                break
            try:
                msgs = []
                if system_instruction:
                    msgs.append(SystemMessage(content=system_instruction))
                msgs.append(HumanMessage(content=prompt))
                res = llm.invoke(msgs)
                text = extract_text_content(res.content).strip()
                if text:
                    return text
            except Exception as e:
                last_err = e
                logger.warning(f"Gemini generate_text failed on '{model_name}': {e}")

        if last_err:
            raise last_err
        raise RuntimeError("Gemini no está configurado. Agrega tu GEMINI_API_KEY en Configuración.")

    def evaluate_job_structured(
        self,
        cv_text: str,
        profile_yaml_text: str,
        job_title: str,
        job_company: str,
        job_location: str,
        is_europe: bool,
        job_description: str,
        use_llm: bool = True,
    ) -> Tuple[JobEvaluation, str]:
        """
        Evaluates a job opening against Fernando's CV and Europe-focused profile using Gemini
        Structured Outputs (Pydantic). Falls back gracefully to deterministic rubric if Gemini
        isn't configured or hits rate limits during massive batch sweeps.
        Returns: (JobEvaluation, evaluated_by_label)
        """
        if use_llm and self.is_configured():
            from backend.agent.prompts import TECHNICAL_EVALUATION_SYSTEM_PROMPT

            sys_prompt = TECHNICAL_EVALUATION_SYSTEM_PROMPT.format(
                cv_text=cv_text[:5000],
                profile_text=profile_yaml_text[:2500],
            )
            user_prompt = (
                f"Evalúa esta vacante:\n"
                f"Título: {job_title}\n"
                f"Empresa: {job_company}\n"
                f"Ubicación: {job_location} (Europa: {'Sí' if is_europe else 'No'})\n"
                f"Descripción:\n{job_description[:3500]}"
            )

            candidates = [self.active_model] + [m for m in ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite") if m != self.active_model]
            for model_name in candidates[:2]:
                llm = self.get_chat_model(temperature=0.1, model_override=model_name)
                if not llm:
                    continue
                try:
                    structured = llm.with_structured_output(JobEvaluation)
                    res = structured.invoke([
                        SystemMessage(content=sys_prompt),
                        HumanMessage(content=user_prompt),
                    ])
                    if isinstance(res, JobEvaluation):
                        return res, model_name
                    if isinstance(res, dict):
                        return JobEvaluation(**res), model_name
                except Exception as e:
                    logger.warning(f"Gemini structured eval failed on '{model_name}' for '{job_title}': {e}")
                    # Try raw JSON fallback once
                    try:
                        raw = llm.invoke([
                            SystemMessage(content=sys_prompt + "\nResponde ÚNICAMENTE con un objeto JSON válido que cumpla JobEvaluation, sin bloques markdown."),
                            HumanMessage(content=user_prompt),
                        ])
                        text = extract_text_content(raw.content)
                        match = re.search(r"\{.*\}", text, re.DOTALL)
                        if match:
                            return JobEvaluation(**json.loads(match.group(0))), model_name
                    except Exception:
                        continue

        return self._heuristic_evaluation(job_title, job_company, job_location, is_europe, job_description), "heuristic-fallback"

    def tailor_cv_structured(
        self,
        cv_text: str,
        job_title: str,
        job_company: str,
        job_domain: str,
        job_description: str,
    ) -> CVTailoringOutput:
        from backend.agent.prompts import CV_TAILORING_SYSTEM_PROMPT

        sys_prompt = CV_TAILORING_SYSTEM_PROMPT.format(
            cv_text=cv_text[:5500],
            job_title=job_title,
            job_company=job_company,
            job_description=job_description[:3500],
        )

        if self.is_configured():
            candidates = [self.active_model] + [m for m in ("gemini-3.1-flash-lite", "gemini-3.5-flash-lite") if m != self.active_model]
            for model_name in candidates[:2]:
                llm = self.get_chat_model(temperature=0.25, model_override=model_name)
                if not llm:
                    continue
                try:
                    structured = llm.with_structured_output(CVTailoringOutput)
                    res = structured.invoke([
                        SystemMessage(content=sys_prompt),
                        HumanMessage(content="Genera las recomendaciones personalizadas de CV en formato estructurado."),
                    ])
                    if isinstance(res, CVTailoringOutput):
                        return res
                    if isinstance(res, dict):
                        return CVTailoringOutput(**res)
                except Exception as e:
                    logger.warning(f"Gemini CV tailoring failed on '{model_name}': {e}")

        return CVTailoringOutput(
            target_role=job_title,
            tailored_summary=(
                f"MSc Computer Engineering student (Automation & Intelligent Cyber-Physical Systems, Politecnico di Torino) "
                f"and Mechatronics Engineer specializing in ROS2/Micro-ROS autonomous robotics, state-space control (LQR/Kalman), "
                f"PyTorch computer vision, and multi-agent LangGraph architectures — tailored for {job_company} ({job_domain})."
            ),
            highlighted_projects=[
                {
                    "name": "Multi-Agent AI Framework for Industrial Fleet Management (Politecnico di Torino / AROL)",
                    "angle": "Arquitectura multi-agente en LangGraph + Qdrant RAG sobre >1,200 páginas de manuales industriales (>90% accuracy en telemetría y fallos).",
                },
                {
                    "name": "Autonomous Mobile Vehicle with ROS2 & Micro-ROS (ASIMOV)",
                    "angle": "Stack completo de navegación autónoma en ROS2, firmware en Micro-ROS y validación de trayectorias en Webots.",
                },
                {
                    "name": "Robot.com (Kiwibot) — Field Robotics Maintenance Analyst",
                    "angle": "Diagnóstico electromecánico y de firmware en campo incrementando la flota operativa de 20 a 33 robots autónomos (+65%).",
                },
            ],
            key_skills_to_emphasize=["ROS2", "C++", "Python", "Micro-ROS", "PyTorch", "Kalman Filtering", "Control Systems", "LangGraph", "Linux", "Docker"],
            recommended_pitch=(
                f"Hola equipo de {job_company}, soy Fernando Velilla, Ingeniero Mecatrónico y estudiante de MSc en Sistemas Ciberfísicos en el Politecnico di Torino. "
                f"Tengo experiencia práctica manteniendo flotas autónomas y desarrollando navegación en ROS2, visión en PyTorch y agentes en LangGraph."
            ),
            cover_letter_snippet=(
                f"Me entusiasma postularme al rol de {job_title} en {job_company}. "
                f"Mi trayectoria combinando ingeniería mecatrónica, control de sistemas ciberfísicos en Turín y despliegue en campo de robots autónomos "
                f"me permite aportar valor inmediato desde el primer día."
            ),
        )

    def _heuristic_evaluation(
        self,
        job_title: str,
        job_company: str,
        job_location: str,
        is_europe: bool,
        job_description: str,
    ) -> JobEvaluation:
        text = f"{job_title} {job_company} {job_location} {job_description}".lower()
        title_lower = job_title.lower()
        score = 48

        matched_skills: List[str] = []
        missing_skills: List[str] = []
        red_flags: List[str] = []

        skill_map = {
            "ros2": "ROS2",
            "ros ": "ROS",
            "micro-ros": "Micro-ROS",
            "python": "Python",
            "c++": "C++",
            "pytorch": "PyTorch",
            "cuda": "CUDA",
            "kalman": "Kalman Filtering",
            "lqr": "LQR Control",
            "control": "Control Systems",
            "simulink": "MATLAB/Simulink",
            "matlab": "MATLAB",
            "embedded": "Embedded C/C++",
            "firmware": "Firmware / RTOS",
            "freertos": "FreeRTOS",
            "slam": "SLAM / Navigation",
            "autonomous": "Autonomous Robotics",
            "perception": "Computer Vision / Perception",
            "langgraph": "LangGraph / AI Agents",
            "llm": "LLM / Agentic AI",
            "qdrant": "Qdrant / RAG",
            "docker": "Docker / Linux",
            "fleet": "Fleet Operations",
            "mechatron": "Mechatronics",
            "kinematics": "Kinematics & Trajectory",
            "hil": "Hardware-in-the-Loop",
        }

        for kw, label in skill_map.items():
            if kw in text and label not in matched_skills:
                matched_skills.append(label)
                score += 4

        # Boost for robotics / physical AI / Europe / internship alignment
        if any(k in title_lower for k in ("robot", "physical ai", "embodied", "autonom", "control", "mechatron", "perception", "slam", "agent", "simulation")):
            score += 12
        if is_europe:
            score += 8
        if any(k in title_lower for k in ("intern", "working student", "werkstudent", "graduate", "junior", "thesis", "new grad")):
            score += 8

        # Missing niche skills check
        for kw, label in [
            ("rust", "Rust"),
            ("fpga", "FPGA / Verilog"),
            ("isaac sim", "NVIDIA Isaac Sim"),
            ("mujoco", "MuJoCo"),
            ("reinforcement learning", "Deep RL (PPO/SAC)"),
            ("jax", "JAX"),
        ]:
            if kw in text and label not in matched_skills:
                missing_skills.append(label)

        # Red flags / penalties
        if any(k in title_lower for k in ("principal", "staff", "director", "head of", "vp ", "manager", "recruiter", "account", "finance", "legal", "sales")):
            red_flags.append("Nivel de seniority o área no alineada con perfil MSc / Robotics Engineer")
            score -= 22
        if "10+ years" in text or "8+ years" in text:
            red_flags.append("Requiere 8-10+ años de experiencia")
            score -= 15
        if not is_europe and "remote" not in text:
            red_flags.append("Presencial fuera de Europa")
            score -= 6

        # Company Tier
        cl = job_company.lower()
        tier = CompanyTier.HIGH_GROWTH_STARTUP
        if any(c in cl for c in ("tesla", "nvidia", "google", "waymo", "deepmind", "apple", "meta", "amazon")):
            tier = CompanyTier.BIG_TECH
        elif any(c in cl for c in ("kuka", "abb", "comau", "bosch", "siemens", "fanuc", "schneider")):
            tier = CompanyTier.INDUSTRIAL_LEADER
        elif any(c in cl for c in ("eth", "epfl", "iit", "fraunhofer", "inria", "dlr", "polito")):
            tier = CompanyTier.RESEARCH_LAB

        # Domain
        domain = JobDomain.PHYSICAL_AI
        if any(k in text for k in ("physical ai", "embodied", "humanoid", "manipulation", "foundation model")):
            domain = JobDomain.PHYSICAL_AI
        elif any(k in text for k in ("amr", "mobile robot", "slam", "navigation", "fleet", "autonomous vehicle", "driving")):
            domain = JobDomain.MOBILE_ROBOTICS
        elif any(k in text for k in ("control", "kalman", "lqr", "estimation", "plc", "dynamics", "actuation")):
            domain = JobDomain.CONTROL_AUTOMATION
        elif any(k in text for k in ("agentic", "langgraph", "multi-agent", "llm", "rag")):
            domain = JobDomain.AGENTIC_AI
        elif any(k in text for k in ("firmware", "embedded", "microcontroller", "mechatron", "pcb", "rtos")):
            domain = JobDomain.EMBEDDED_MECHATRONICS

        # Seniority Fit
        if any(k in title_lower for k in ("intern", "student", "werkstudent", "thesis")):
            seniority = SeniorityFit.INTERN_STUDENT
        elif any(k in title_lower for k in ("junior", "graduate", "entry", "new grad", "associate")):
            seniority = SeniorityFit.ENTRY_JUNIOR
        elif any(k in title_lower for k in ("senior", "sr.")):
            seniority = SeniorityFit.SENIOR
        elif any(k in title_lower for k in ("principal", "staff", "director", "vp ")):
            seniority = SeniorityFit.MISMATCH
        else:
            seniority = SeniorityFit.MID_LEVEL

        score = max(15, min(97, score))
        region_note = "en Europa" if is_europe else "fuera de Europa"
        skills_str = ", ".join(matched_skills[:4]) if matched_skills else "bases en ingeniería mecatrónica"
        reasoning = (
            f"Vacante {region_note} en el área de {domain.value} con afinidad de {score}/100. "
            f"Coincide con tu perfil en {skills_str} y el foco técnico de {job_company}."
        )

        return JobEvaluation(
            match_score=score,
            domain_category=domain,
            company_tier=tier,
            seniority_fit=seniority,
            matched_skills=matched_skills[:6] or ["Python", "Robotics"],
            missing_skills=missing_skills[:3],
            red_flags=red_flags,
            reasoning_summary=reasoning,
        )


gemini_service = GeminiService()
