import asyncio
import json
import logging
from typing import AsyncGenerator, Dict, Any, List, Optional
from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage, ToolMessage
from langgraph.prebuilt import create_react_agent
from backend.agent.prompts import CHAT_AGENT_SYSTEM_PROMPT
from backend.agent.tools import ALL_TOOLS, load_cv_and_profile
from backend.llm_router import router

logger = logging.getLogger(__name__)


def get_conversational_agent():
    """
    Instantiates the LangGraph React Agent with active tools.
    """
    llm = router.get_llm(task_type="chat")
    if not llm:
        return None

    try:
        agent = create_react_agent(
            model=llm,
            tools=ALL_TOOLS,
            prompt=CHAT_AGENT_SYSTEM_PROMPT,
        )
        return agent
    except Exception as e:
        logger.error(f"Error creating LangGraph React Agent: {e}")
        return None


async def stream_chat_response(
    message: str,
    history: List[Dict[str, str]],
    active_job_id: Optional[int] = None
) -> AsyncGenerator[Dict[str, Any], None]:
    """
    Yields event dictionaries for SSE streaming:
    - {"type": "tool_start", "tool": name, "input": args}
    - {"type": "tool_end", "tool": name, "output": summary}
    - {"type": "content_chunk", "chunk": text}
    - {"type": "done", "full_content": text}
    """
    agent = get_conversational_agent()

    # Prepend active job context if provided
    augmented_message = message
    if active_job_id:
        augmented_message = f"[Contexto de Vacante Activa ID: {active_job_id}]\n{message}"

    messages: List[BaseMessage] = []
    for h in history[-8:]:
        role = h.get("role", "user")
        content = h.get("content", "")
        if role == "user":
            messages.append(HumanMessage(content=content))
        elif role == "assistant":
            messages.append(AIMessage(content=content))

    messages.append(HumanMessage(content=augmented_message))

    if agent is not None:
        try:
            full_text = ""
            async for event in agent.astream_events({"messages": messages}, version="v2"):
                kind = event["event"]

                # Tool started
                if kind == "on_tool_start":
                    tool_name = event.get("name", "tool")
                    tool_input = event.get("data", {}).get("input", {})
                    yield {
                        "type": "tool_start",
                        "tool": tool_name,
                        "input": str(tool_input)
                    }

                # Tool ended
                elif kind == "on_tool_end":
                    tool_name = event.get("name", "tool")
                    tool_output = str(event.get("data", {}).get("output", ""))
                    yield {
                        "type": "tool_end",
                        "tool": tool_name,
                        "output": tool_output[:300] + ("..." if len(tool_output) > 300 else "")
                    }

                # Stream model token
                elif kind == "on_chat_model_stream":
                    chunk = event.get("data", {}).get("chunk")
                    if chunk and hasattr(chunk, "content") and chunk.content:
                        text_chunk = str(chunk.content)
                        full_text += text_chunk
                        yield {
                            "type": "content_chunk",
                            "chunk": text_chunk
                        }

            yield {"type": "done", "full_content": full_text}
            return
        except Exception as e:
            logger.error(f"Error in LangGraph agent streaming: {e}")
            yield {
                "type": "content_chunk",
                "chunk": f"\n\n*[Aviso del agente: Error en stream LLM ({str(e)}). Usando motor resolutor alternativo]*\n\n"
            }

    # Resilient fallback handler if no external/local LLM is active
    async for item in _fallback_chat_handler(message, active_job_id):
        yield item


async def _fallback_chat_handler(message: str, active_job_id: Optional[int] = None) -> AsyncGenerator[Dict[str, Any], None]:
    msg_lower = message.lower()

    # Intent 1: Search / Query jobs or internships
    if any(k in msg_lower for k in ["oferta", "ofertas", "internship", "internships", "vacante", "vacantes", "busca", "buscar", "europa", "posiciones", "startups", "c++", "ros"]):
        yield {"type": "tool_start", "tool": "query_local_database", "input": f"query='{message}'"}
        await asyncio.sleep(0.3)
        from backend.agent.tools import query_local_database
        res = query_local_database.invoke({"sql_or_semantic_query": message})
        yield {"type": "tool_end", "tool": "query_local_database", "output": "Búsqueda completada"}
        for word in res.split(" "):
            yield {"type": "content_chunk", "chunk": word + " "}
            await asyncio.sleep(0.01)
        yield {"type": "done", "full_content": res}
        return

    # Intent 2: Research specific company
    if any(k in msg_lower for k in ["investiga", "investigar", "empresa", "portal"]) or any(c in msg_lower for c in ["figure", "1x", "tesla", "boston", "agility", "sanctuary", "waymo"]):
        company = "Figure AI"
        for name in ["Figure AI", "Boston Dynamics", "Sanctuary AI", "Agility Robotics", "1X", "Tesla", "Waymo", "Physical Intelligence"]:
            if name.lower() in msg_lower:
                company = name
                break
        yield {"type": "tool_start", "tool": "research_company", "input": f"company_name='{company}'"}
        await asyncio.sleep(0.3)
        from backend.agent.tools import research_company
        res = research_company.invoke({"company_name": company})
        yield {"type": "tool_end", "tool": "research_company", "output": f"Datos de {company} obtenidos"}
        for word in res.split(" "):
            yield {"type": "content_chunk", "chunk": word + " "}
            await asyncio.sleep(0.01)
        yield {"type": "done", "full_content": res}
        return

    # Intent 3: Tailor CV specifically
    if any(k in msg_lower for k in ["adaptar mi cv", "adaptar cv", "personalizar cv", "tailor", "adaptar perfil"]):
        target_id = active_job_id
        if not target_id:
            # Pick highest score job from DB
            from backend.database import SyncSessionLocal
            from backend.models import Evaluation, Job
            from sqlalchemy import desc, select
            session = SyncSessionLocal()
            try:
                top_job = session.execute(
                    select(Job).join(Evaluation).order_by(desc(Evaluation.match_score)).limit(1)
                ).scalar_one_or_none()
                target_id = top_job.id if top_job else 1
            finally:
                session.close()

        yield {"type": "tool_start", "tool": "tailor_cv_for_job", "input": f"job_id={target_id}"}
        await asyncio.sleep(0.3)
        from backend.agent.tools import tailor_cv_for_job
        res = tailor_cv_for_job.invoke({"job_id": target_id})
        yield {"type": "tool_end", "tool": "tailor_cv_for_job", "output": "Recomendaciones generadas"}
        for word in res.split(" "):
            yield {"type": "content_chunk", "chunk": word + " "}
            await asyncio.sleep(0.01)
        yield {"type": "done", "full_content": res}
        return

    # Default informative response
    default_text = (
        f"Hola Fernando. Como tu asistente agéntico en **Robótica y Physical AI**, estoy conectado a tu CV (`data/cv.md`) "
        f"y a tus tableros ATS favoritos (Greenhouse, Lever, Ashby, JobSpy).\n\n"
        f"Puedo ayudarte con las siguientes acciones inmediatas:\n"
        f"1. **Investigar una empresa:** *'Investiga Figure AI y sus vacantes actuales'*\n"
        f"2. **Analizar una oferta por URL:** *'Analiza esta vacante: https://... y calcula mi Match Score'*\n"
        f"3. **Adaptar tu CV:** *'¿Cómo adapto mi CV para la vacante activa?'*\n"
        f"4. **Consultar la base de datos local:** *'¿Cuáles ofertas en Europa piden ROS2 y C++?'*\n\n"
        f"¿En qué nos enfocamos ahora?"
    )
    for word in default_text.split(" "):
        yield {"type": "content_chunk", "chunk": word + " "}
        await asyncio.sleep(0.01)
    yield {"type": "done", "full_content": default_text}

