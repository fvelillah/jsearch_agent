import json
import logging
import yaml
from typing import Optional
from langchain_core.tools import tool
from sqlalchemy import or_, select
from backend.config import CV_PATH, PROFILE_PATH
from backend.database import (
    SyncSessionLocal,
    index_job_in_qdrant,
    search_similar_jobs,
)
from backend.llm_router import router
from backend.models import (
    CVTailoring,
    CVTailoringOutput,
    Evaluation,
    Job,
    JobStatus,
)
from backend.scrapers.ats_scraper import ats_scraper
from backend.scrapers.jobspy_runner import jobspy_runner
from backend.scrapers.web_researcher import web_researcher

logger = logging.getLogger(__name__)


def load_cv_and_profile() -> tuple[str, str, dict]:
    cv_text = ""
    profile_text = ""
    profile_dict = {}
    if CV_PATH.exists():
        cv_text = CV_PATH.read_text(encoding="utf-8")
    if PROFILE_PATH.exists():
        profile_text = PROFILE_PATH.read_text(encoding="utf-8")
        try:
            profile_dict = yaml.safe_load(profile_text) or {}
        except Exception:
            pass
    return cv_text, profile_text, profile_dict


@tool
def search_custom_jobs(query: str, location: str = "Europe", company_type: str = "all") -> str:
    """
    Search for jobs matching specific criteria (e.g. query='Physical AI', location='Remote', company_type='all').
    Scrapes ATS boards and job search engines, scores matches against CV, and returns top opportunities.
    """
    cv_text, profile_text, profile_dict = load_cv_and_profile()

    # Direct synchronous scrape
    scraped_jobs = jobspy_runner._sync_scrape(
        search_term=query,
        location=location,
        results_wanted=6,
        sites=["indeed"]
    )

    if not scraped_jobs:
        return f"No se encontraron nuevas vacantes inmediatas para la búsqueda '{query}' en '{location}'. Intenta ampliar los términos o buscar una empresa específica con research_company."

    session = SyncSessionLocal()
    added_summaries = []
    try:
        for raw in scraped_jobs[:4]:
            existing = session.execute(
                select(Job).where(Job.content_hash == raw["content_hash"])
            ).scalar_one_or_none()

            if existing:
                continue

            eval_res = router.evaluate_job_structured(
                cv_text=cv_text,
                profile_yaml_text=profile_text,
                job_title=raw["title"],
                job_company=raw["company"],
                job_description=raw["description"],
            )

            job = Job(
                content_hash=raw["content_hash"],
                title=raw["title"],
                company=raw["company"],
                company_tier=eval_res.company_tier.value,
                domain_category=eval_res.domain_category.value,
                location=raw["location"],
                location_type=raw["location_type"],
                url=raw["url"],
                source=raw["source"],
                description=raw["description"],
                status=JobStatus.NEW.value,
            )
            session.add(job)
            session.flush()

            evaluation = Evaluation(
                job_id=job.id,
                match_score=eval_res.match_score,
                domain_category=eval_res.domain_category.value,
                seniority_fit=eval_res.seniority_fit.value,
                matched_skills_json=json.dumps(eval_res.matched_skills),
                missing_skills_json=json.dumps(eval_res.missing_skills),
                red_flags_json=json.dumps(eval_res.red_flags),
                reasoning_summary=eval_res.reasoning_summary,
            )
            session.add(evaluation)
            session.commit()

            index_job_in_qdrant(
                job_id=job.id,
                title=job.title,
                company=job.company,
                description=job.description,
                domain=job.domain_category,
                score=eval_res.match_score
            )

            added_summaries.append(
                f"- **{job.title}** en **{job.company}** (ID: {job.id}) | Score: {eval_res.match_score}/100 | Ubicación: {job.location}\n"
                f"  *Skills coincidentes:* {', '.join(eval_res.matched_skills[:4])}\n"
                f"  *Justificación:* {eval_res.reasoning_summary}\n"
                f"  *Enlace:* {job.url}"
            )
    finally:
        session.close()

    if not added_summaries:
        return f"Las vacantes encontradas para '{query}' ya estaban registradas y evaluadas en la base de datos."

    return f"Se encontraron y guardaron {len(added_summaries)} vacantes relevantes:\n\n" + "\n\n".join(added_summaries)


@tool
def research_company(company_name: str) -> str:
    """
    Researches a robotics or Physical AI company: core technology, product lines, tech stack,
    and open positions.
    """
    data = web_researcher.research_company_sync(company_name)

    # Check if we have active jobs from this company in our local DB
    session = SyncSessionLocal()
    company_jobs = []
    try:
        jobs = session.execute(
            select(Job).where(Job.company.ilike(f"%{company_name}%")).limit(5)
        ).scalars().all()
        for j in jobs:
            score = j.evaluation.match_score if j.evaluation else "N/A"
            company_jobs.append(f"- [{j.title}]({j.url}) (Score: {score})")
    finally:
        session.close()

    jobs_section = "\n".join(company_jobs) if company_jobs else "No hay vacantes registradas aún en la base de datos local para esta empresa."

    return f"""### Investigación de Empresa: {company_name}
- **Sector:** {data.get('industry', 'Robótica & Physical AI')}
- **Enfoque Tecnológico:** {data.get('summary')}
- **Stack habitual:** {', '.join(data.get('technologies', []))}

**Vacantes actuales detectadas en base de datos:**
{jobs_section}

*Sugerencia:* Puedes pedirme analizar la URL de una vacante específica de {company_name} usando `analyze_specific_job_url(url)`."""


@tool
def analyze_specific_job_url(url: str) -> str:
    """
    Scrapes an arbitrary job opening URL, extracts its requirements, computes a structured Match Score
    against Fernando's CV, and persists it into the SQLite database and Qdrant index.
    """
    raw_job = web_researcher.extract_job_from_url_sync(url)

    cv_text, profile_text, _ = load_cv_and_profile()

    eval_res = router.evaluate_job_structured(
        cv_text=cv_text,
        profile_yaml_text=profile_text,
        job_title=raw_job["title"],
        job_company=raw_job["company"],
        job_description=raw_job["description"],
    )

    session = SyncSessionLocal()
    try:
        existing = session.execute(
            select(Job).where(Job.content_hash == raw_job["content_hash"])
        ).scalar_one_or_none()

        if existing:
            job = existing
            job.title = raw_job["title"]
            job.description = raw_job["description"]
        else:
            job = Job(
                content_hash=raw_job["content_hash"],
                title=raw_job["title"],
                company=raw_job["company"],
                company_tier=eval_res.company_tier.value,
                domain_category=eval_res.domain_category.value,
                location=raw_job["location"],
                location_type=raw_job["location_type"],
                url=raw_job["url"],
                source=raw_job["source"],
                description=raw_job["description"],
                status=JobStatus.NEW.value,
            )
            session.add(job)
            session.flush()

        # Update or create evaluation
        if job.evaluation:
            eval_obj = job.evaluation
            eval_obj.match_score = eval_res.match_score
            eval_obj.domain_category = eval_res.domain_category.value
            eval_obj.seniority_fit = eval_res.seniority_fit.value
            eval_obj.matched_skills_json = json.dumps(eval_res.matched_skills)
            eval_obj.missing_skills_json = json.dumps(eval_res.missing_skills)
            eval_obj.red_flags_json = json.dumps(eval_res.red_flags)
            eval_obj.reasoning_summary = eval_res.reasoning_summary
        else:
            eval_obj = Evaluation(
                job_id=job.id,
                match_score=eval_res.match_score,
                domain_category=eval_res.domain_category.value,
                seniority_fit=eval_res.seniority_fit.value,
                matched_skills_json=json.dumps(eval_res.matched_skills),
                missing_skills_json=json.dumps(eval_res.missing_skills),
                red_flags_json=json.dumps(eval_res.red_flags),
                reasoning_summary=eval_res.reasoning_summary,
            )
            session.add(eval_obj)

        session.commit()

        index_job_in_qdrant(
            job_id=job.id,
            title=job.title,
            company=job.company,
            description=job.description,
            domain=job.domain_category,
            score=eval_res.match_score
        )

        return f"""### Vacante Analizada y Guardada con Éxito (ID: {job.id})
- **Puesto:** {job.title}
- **Empresa:** {job.company} ({eval_res.company_tier.value})
- **Ubicación:** {job.location} ({job.location_type})
- **Match Score:** **{eval_res.match_score} / 100**
- **Categoría:** {eval_res.domain_category.value} | **Seniority:** {eval_res.seniority_fit.value}
- **Skills Coincidentes:** {', '.join(eval_res.matched_skills)}
- **Skills Faltantes:** {', '.join(eval_res.missing_skills) if eval_res.missing_skills else 'Ninguna crítica detectada'}
- **Evaluación Técnica:** {eval_res.reasoning_summary}
- **URL:** {job.url}"""
    finally:
        session.close()


@tool
def tailor_cv_for_job(job_id: int) -> str:
    """
    Analyzes a saved job by ID and generates customized recommendations for Fernando Velilla's CV:
    projects to highlight, metrics to emphasize, keywords, and outreach pitch.
    """
    session = SyncSessionLocal()
    try:
        job = session.execute(
            select(Job).where(Job.id == job_id)
        ).scalar_one_or_none()

        if not job:
            return f"No se encontró la vacante con ID {job_id} en la base de datos."

        cv_text, _, _ = load_cv_and_profile()
        from backend.agent.prompts import CV_TAILORING_SYSTEM_PROMPT
        from langchain_core.messages import HumanMessage, SystemMessage

        prompt = CV_TAILORING_SYSTEM_PROMPT.format(
            cv_text=cv_text,
            job_title=job.title,
            job_company=job.company,
            job_description=job.description[:4000],
        )

        llm = router.get_llm(task_type="tailor")
        tailor_result = None

        if llm:
            try:
                structured_llm = llm.with_structured_output(CVTailoringOutput)
                res = structured_llm.invoke([
                    SystemMessage(content=prompt),
                    HumanMessage(content="Genera las recomendaciones de adaptación del CV.")
                ])
                if isinstance(res, CVTailoringOutput):
                    tailor_result = res
                elif isinstance(res, dict):
                    tailor_result = CVTailoringOutput(**res)
            except Exception as e:
                logger.warning(f"Structured CV tailoring failed, generating rule-based advice: {e}")

        if not tailor_result:
            tailor_result = CVTailoringOutput(
                target_role=job.title,
                tailored_summary=(
                    f"MSc Computer Engineering specializing in Automation & Cyber-Physical Systems (Politecnico di Torino) "
                    f"and Mechatronics Engineer with hands-on expertise in autonomous mobile robotics, real-time control (LQR/Kalman), "
                    f"and embedded C++/ROS2. Strong track record in multi-agent AI systems (LangGraph) and deep learning for industrial robotics, "
                    f"targeted at advancing {job.company}'s mission in {job.domain_category}."
                ),
                highlighted_projects=[
                    {
                        "name": "Multi-Agent AI Framework for Industrial Fleet Management (Politecnico di Torino / AROL)",
                        "angle": "Destacar la orquestación en LangGraph y Qdrant sobre 1,200+ páginas de manuales industriales y la precisión >90% en telemetría de fallos."
                    },
                    {
                        "name": "Autonomous Mobile Vehicle with ROS2 & Micro-ROS",
                        "angle": "Enfatizar el desarrollo de navegación diferencial, firmware de bajo nivel y validación de trayectorias en Webots."
                    },
                    {
                        "name": "Experiencia en Robot.com (Kiwibot)",
                        "angle": "Resaltar el diagnóstico electromecánico y de firmware en campo y el crecimiento de la flota operativa de 20 a 33 robots autónomos."
                    }
                ],
                key_skills_to_emphasize=["ROS2", "C++", "Python", "Kalman Filtering", "Micro-ROS", "State Estimation", "PyTorch", "Docker"],
                recommended_pitch=(
                    f"Hola, veo que en {job.company} están buscando un {job.title}. Como Ingeniero Mecatrónico y estudiante de Maestría en Sistemas Ciberfísicos en el Politécnico de Turín, "
                    f"he desplegado flotas autónomas con ROS2/Micro-ROS y agentes con LangGraph. Me encantaría compartir cómo mi experiencia puede acelerar su desarrollo."
                ),
                cover_letter_snippet=(
                    f"Me dirijo a ustedes con gran entusiasmo para presentar mi candidatura al puesto de {job.title} en {job.company}. "
                    f"Mi sólida formación en control de sistemas ciberfísicos y robótica autónoma, combinada con experiencia práctica en diagnóstico de flotas autónomas en Robot.com, "
                    f"me posiciona para aportar valor inmediato a su equipo de ingeniería."
                )
            )

        existing_t = session.execute(
            select(CVTailoring).where(CVTailoring.job_id == job.id)
        ).scalar_one_or_none()

        if existing_t:
            existing_t.tailored_summary = tailor_result.tailored_summary
            existing_t.highlighted_projects_json = json.dumps(tailor_result.highlighted_projects)
            existing_t.emphasized_skills_json = json.dumps(tailor_result.key_skills_to_emphasize)
            existing_t.cover_letter_snippet = tailor_result.cover_letter_snippet
        else:
            new_t = CVTailoring(
                job_id=job.id,
                tailored_summary=tailor_result.tailored_summary,
                highlighted_projects_json=json.dumps(tailor_result.highlighted_projects),
                emphasized_skills_json=json.dumps(tailor_result.key_skills_to_emphasize),
                cover_letter_snippet=tailor_result.cover_letter_snippet,
            )
            session.add(new_t)
        session.commit()

        projects_md = "\n".join([f"- **{p.get('name')}:** {p.get('angle')}" for p in tailor_result.highlighted_projects])
        return f"""### Plan de Adaptación de CV para: {job.title} ({job.company})

**1. Perfil Profesional Personalizado:**
> {tailor_result.tailored_summary}

**2. Proyectos de Fernando a destacar prioritariamente:**
{projects_md}

**3. Habilidades y Palabras Clave Clave:**
`{', '.join(tailor_result.key_skills_to_emphasize)}`

**4. Elevator Pitch para Recruiter / Hiring Manager:**
"{tailor_result.recommended_pitch}"

**5. Extracto de Mensaje / Carta:**
"{tailor_result.cover_letter_snippet}"
"""
    finally:
        session.close()


@tool
def query_local_database(sql_or_semantic_query: str) -> str:
    """
    Query the saved jobs database using text or natural language.
    Searches both structured SQLite attributes (title, company, status, score) and Qdrant semantic vectors.
    """
    session = SyncSessionLocal()
    try:
        similar = search_similar_jobs(sql_or_semantic_query, limit=5)
        job_ids = [s["job_id"] for s in similar if s.get("job_id")]

        stmt = (
            select(Job)
            .join(Evaluation, isouter=True)
            .where(
                or_(
                    Job.id.in_(job_ids),
                    Job.title.ilike(f"%{sql_or_semantic_query}%"),
                    Job.company.ilike(f"%{sql_or_semantic_query}%"),
                    Job.domain_category.ilike(f"%{sql_or_semantic_query}%"),
                    Job.description.ilike(f"%{sql_or_semantic_query}%"),
                )
            )
            .limit(8)
        )
        jobs = session.execute(stmt).scalars().all()

        if not jobs:
            return f"No se encontraron vacantes en la base de datos local que coincidan con '{sql_or_semantic_query}'. Puedes lanzar un nuevo barrido o buscar en la web."

        output = [f"Resultados en base de datos local ({len(jobs)} encontrados):"]
        for j in jobs:
            score = j.evaluation.match_score if j.evaluation else "N/A"
            domain = j.domain_category or "Robotics"
            skills = ", ".join(j.evaluation.matched_skills[:3]) if j.evaluation else ""
            output.append(
                f"- **[ID {j.id}] {j.title}** en **{j.company}** | Score: {score}/100 | Categoría: {domain} | Estado: `{j.status}`\n"
                f"  *Ubicación:* {j.location} | *Skills:* {skills} | [Ver Oferta]({j.url})"
            )

        return "\n".join(output)
    finally:
        session.close()


ALL_TOOLS = [
    search_custom_jobs,
    research_company,
    analyze_specific_job_url,
    tailor_cv_for_job,
    query_local_database,
]
