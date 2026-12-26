import json
import logging
import os
import re
from typing import Any, Dict, List, Literal, Optional, Type
import httpx
from pydantic import BaseModel
from langchain_core.language_models.chat_models import BaseChatModel
from langchain_core.messages import BaseMessage, HumanMessage, SystemMessage
from backend.config import settings
from backend.models import (
    CompanyTier,
    CVTailoringOutput,
    JobDomain,
    JobEvaluation,
    SeniorityFit,
)

logger = logging.getLogger(__name__)


class LLMRouter:
    def __init__(self):
        self.provider: str = settings.ACTIVE_PROVIDER  # "local", "api", "hybrid"
        self.model_name: str = settings.ACTIVE_MODEL_NAME
        self.ollama_base_url: str = settings.OLLAMA_BASE_URL

    def set_config(self, provider: str, model_name: Optional[str] = None):
        if provider in ["local", "api", "hybrid"]:
            self.provider = provider
        if model_name:
            if "2.5" in model_name or "3.8" in model_name:
                model_name = "gemini-3.5-flash"
            self.model_name = model_name
        logger.info(f"LLMRouter updated: provider={self.provider}, model={self.model_name}")

    def check_ollama_status(self) -> tuple[bool, List[str]]:
        try:
            with httpx.Client(timeout=2.0) as client:
                res = client.get(f"{self.ollama_base_url}/api/tags")
                if res.status_code == 200:
                    models = [m.get("name") for m in res.json().get("models", [])]
                    return True, models
        except Exception:
            pass
        return False, []

    def get_available_api_providers(self) -> List[str]:
        providers = []
        if settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY"):
            providers.append("gemini")
        if settings.DEEPSEEK_API_KEY or os.environ.get("DEEPSEEK_API_KEY"):
            providers.append("deepseek")
        if settings.OPENAI_API_KEY or os.environ.get("OPENAI_API_KEY"):
            providers.append("openai")
        return providers

    def get_status(self) -> Dict[str, Any]:
        ollama_online, ollama_models = self.check_ollama_status()
        apis = self.get_available_api_providers()
        return {
            "active_provider": self.provider,
            "active_model_name": self.model_name,
            "ollama_online": ollama_online,
            "ollama_models": ollama_models,
            "api_providers_available": apis,
        }

    def _get_api_llm(self, temperature: float = 0.2) -> Optional[BaseChatModel]:
        gemini_key = settings.GEMINI_API_KEY or os.environ.get("GEMINI_API_KEY")
        deepseek_key = settings.DEEPSEEK_API_KEY or os.environ.get("DEEPSEEK_API_KEY")
        openai_key = settings.OPENAI_API_KEY or os.environ.get("OPENAI_API_KEY")

        # 1. Gemini
        if gemini_key and ("gemini" in self.model_name.lower() or not (deepseek_key or openai_key)):
            try:
                from langchain_google_genai import ChatGoogleGenerativeAI
                model = "gemini-3.5-flash" if ("2.5" in self.model_name or "3.8" in self.model_name or "gemini" not in self.model_name.lower()) else self.model_name
                return ChatGoogleGenerativeAI(
                    model=model,
                    google_api_key=gemini_key,
                    temperature=temperature,
                )
            except Exception as e:
                logger.error(f"Error initializing ChatGoogleGenerativeAI: {e}")

        # 2. DeepSeek
        if deepseek_key and ("deepseek" in self.model_name.lower() or not openai_key):
            try:
                from langchain_openai import ChatOpenAI
                return ChatOpenAI(
                    model="deepseek-chat",
                    openai_api_key=deepseek_key,
                    openai_api_base="https://api.deepseek.com",
                    temperature=temperature,
                )
            except Exception as e:
                logger.error(f"Error initializing DeepSeek ChatOpenAI: {e}")

        # 3. OpenAI
        if openai_key:
            try:
                from langchain_openai import ChatOpenAI
                model = self.model_name if "gpt" in self.model_name.lower() else "gpt-4o-mini"
                return ChatOpenAI(
                    model=model,
                    openai_api_key=openai_key,
                    temperature=temperature,
                )
            except Exception as e:
                logger.error(f"Error initializing OpenAI ChatOpenAI: {e}")

        return None

    def _get_local_llm(self, temperature: float = 0.1) -> Optional[BaseChatModel]:
        ollama_online, ollama_models = self.check_ollama_status()
        if not ollama_online or not ollama_models:
            return None

        # Resolve model name against actually installed models
        chosen_model = None
        for m in ollama_models:
            if self.model_name in m or m in self.model_name:
                chosen_model = m
                break
        if not chosen_model:
            # Check default
            for m in ollama_models:
                if settings.DEFAULT_LOCAL_MODEL in m:
                    chosen_model = m
                    break
        if not chosen_model:
            # Pick first installed model (e.g. qwen2.5:3b)
            chosen_model = ollama_models[0]

        try:
            from langchain_ollama import ChatOllama
            return ChatOllama(
                base_url=self.ollama_base_url,
                model=chosen_model,
                temperature=temperature,
            )
        except Exception as e:
            logger.error(f"Error initializing ChatOllama: {e}")
            return None

    def get_llm(
        self,
        task_type: Literal["eval", "chat", "tailor", "extraction"] = "chat",
        temperature: float = 0.2
    ) -> Optional[BaseChatModel]:
        """
        Dynamically selects LLM based on task type and active routing mode:
        - Local: Always Ollama if available
        - API: Low-cost API
        - Hybrid: Local for batch eval/extraction; API for interactive chat/tailoring
        """
        if self.provider == "local":
            local_llm = self._get_local_llm(temperature)
            if local_llm:
                return local_llm
            # fallback to API if local unavailable
            return self._get_api_llm(temperature)

        elif self.provider == "api":
            api_llm = self._get_api_llm(temperature)
            if api_llm:
                return api_llm
            return self._get_local_llm(temperature)

        else:  # hybrid smart routing
            if task_type in ["eval", "extraction"]:
                # Prefer local for bulk work, fallback to API
                local_llm = self._get_local_llm(temperature)
                if local_llm:
                    return local_llm
                return self._get_api_llm(temperature)
            else:
                # Prefer API for chat & tailoring
                api_llm = self._get_api_llm(temperature)
                if api_llm:
                    return api_llm
                return self._get_local_llm(temperature)

    def evaluate_job_structured(
        self,
        cv_text: str,
        profile_yaml_text: str,
        job_title: str,
        job_company: str,
        job_description: str,
    ) -> JobEvaluation:
        """
        Evaluates a job against the candidate CV and profile using structured output,
        with a robust heuristic fallback if no LLM is currently reachable.
        """
        from backend.agent.prompts import TECHNICAL_EVALUATION_SYSTEM_PROMPT

        system_msg = TECHNICAL_EVALUATION_SYSTEM_PROMPT.format(
            cv_text=cv_text,
            profile_text=profile_yaml_text,
        )
        user_msg = f"""Analyze this job opening:
Title: {job_title}
Company: {job_company}
Description:
{job_description[:4000]}
"""

        llm = self.get_llm(task_type="eval", temperature=0.1)

        if llm:
            try:
                structured_llm = llm.with_structured_output(JobEvaluation)
                res = structured_llm.invoke([
                    SystemMessage(content=system_msg),
                    HumanMessage(content=user_msg)
                ])
                if isinstance(res, JobEvaluation):
                    return res
                if isinstance(res, dict):
                    return JobEvaluation(**res)
            except Exception as e:
                logger.warning(f"Structured output with LLM failed, retrying with raw prompt parsing: {e}")
                try:
                    raw_res = llm.invoke([
                        SystemMessage(content=system_msg + "\nRespond STRICTLY with a valid JSON matching the JobEvaluation schema, with no markdown backticks."),
                        HumanMessage(content=user_msg)
                    ])
                    text = raw_res.content if hasattr(raw_res, "content") else str(raw_res)
                    # Extract JSON substring if needed
                    json_match = re.search(r"\{.*\}", text, re.DOTALL)
                    if json_match:
                        parsed = json.loads(json_match.group(0))
                        return JobEvaluation(**parsed)
                except Exception as e2:
                    logger.error(f"Fallback LLM extraction failed: {e2}")

        # Deterministic Heuristic Fallback (guarantees system runs even offline)
        return self._heuristic_evaluation(
            job_title=job_title,
            job_company=job_company,
            job_description=job_description
        )

    def _heuristic_evaluation(self, job_title: str, job_company: str, job_description: str) -> JobEvaluation:
        text = f"{job_title} {job_company} {job_description}".lower()
        score = 50

        matched_skills = []
        missing_skills = []
        red_flags = []

        keywords_map = {
            "ros": "ROS/ROS2",
            "ros2": "ROS2",
            "python": "Python",
            "c++": "C++",
            "control": "State Feedback & Control",
            "kalman": "Kalman Filtering",
            "lqr": "LQR Control",
            "langgraph": "LangGraph / Agents",
            "qdrant": "Qdrant Vector DB",
            "pytorch": "PyTorch",
            "embedded": "Embedded Systems (ARM)",
            "simulation": "Simulation (Webots/Simulink)",
            "simulink": "MATLAB/Simulink",
            "fleet": "Autonomous Fleet Management",
            "micro-ros": "Micro-ROS",
        }

        missing_pool = [
            ("rust", "Rust"),
            ("cuda kernel", "Low-level CUDA kernel optimization"),
            ("pcb", "High-frequency PCB Layout"),
            ("fpga", "FPGA / Verilog"),
            ("reinforcement learning", "Deep RL (PPO/SAC)"),
        ]

        for kw, label in keywords_map.items():
            if kw in text:
                matched_skills.append(label)
                score += 4

        for kw, label in missing_pool:
            if kw in text and label not in matched_skills:
                missing_skills.append(label)

        # Check negative signals / red flags
        if "10+ years" in text or "staff principal" in text:
            red_flags.append("Requires 10+ years (Principal level)")
            score -= 15
        if "php" in text or "ruby" in text or "sales representative" in text:
            red_flags.append("Non-relevant enterprise stack/sales role")
            score -= 30

        # Company tier detection
        company_lower = job_company.lower()
        tier = CompanyTier.HIGH_GROWTH_STARTUP
        if any(c in company_lower for c in ["tesla", "nvidia", "google", "waymo", "apple"]):
            tier = CompanyTier.BIG_TECH
            score += 5
        elif any(c in company_lower for c in ["kuka", "abb", "comau", "fanuc", "bosch"]):
            tier = CompanyTier.INDUSTRIAL_LEADER
            score += 3
        elif any(c in company_lower for c in ["figure", "1x", "agility", "sanctuary", "physical intelligence", "skild"]):
            tier = CompanyTier.HIGH_GROWTH_STARTUP
            score += 8

        # Domain category
        domain = JobDomain.PHYSICAL_AI
        if "physical ai" in text or "embodied" in text:
            domain = JobDomain.PHYSICAL_AI
        elif "mobile" in text or "amr" in text or "navigation" in text or "slam" in text:
            domain = JobDomain.MOBILE_ROBOTICS
        elif "control" in text or "lqr" in text or "estimation" in text:
            domain = JobDomain.CONTROL_AUTOMATION
        elif "agent" in text or "llm" in text or "rag" in text:
            domain = JobDomain.AGENTIC_AI
        elif "firmware" in text or "embedded" in text or "microcontroller" in text:
            domain = JobDomain.EMBEDDED_MECHATRONICS

        # Clamp score
        score = max(20, min(98, score))

        reasoning = (
            f"Evaluación con alta afinidad en {domain.value}. "
            f"El perfil del candidato coincide en {len(matched_skills)} competencias clave ({', '.join(matched_skills[:3]) if matched_skills else 'principios mecatrónicos'}), "
            f"encajando con el foco tecnológico de {job_company}."
        )

        return JobEvaluation(
            match_score=score,
            domain_category=domain,
            company_tier=tier,
            seniority_fit=SeniorityFit.ENTRY_JUNIOR if score > 75 else SeniorityFit.MID_LEVEL,
            matched_skills=matched_skills[:6] if matched_skills else ["Python", "Mechatronics"],
            missing_skills=missing_skills[:3],
            red_flags=red_flags,
            reasoning_summary=reasoning,
        )


router = LLMRouter()
