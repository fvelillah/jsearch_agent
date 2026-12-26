import json
import logging
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional
from apscheduler.schedulers.asyncio import AsyncIOScheduler
from apscheduler.triggers.cron import CronTrigger
from sqlalchemy import desc, select
from backend.config import save_runtime_overrides, settings
from backend.database import SyncSessionLocal
from backend.gemini_client import gemini_service
from backend.models import Evaluation, Job, ReportLog
from backend.notifications.dispatcher import dispatcher

logger = logging.getLogger(__name__)

DAILY_JOB_ID = "jsearch_daily_report_job"


class DailyReportScheduler:
    """
    Runs inside FastAPI while the application is alive.
    Automatically executes a fresh Europe robotics discovery sweep (optional)
    and dispatches a daily Gemini-curated job digest to Telegram and/or WhatsApp.
    """

    def __init__(self) -> None:
        self.scheduler = AsyncIOScheduler()
        self._started = False

    def start(self) -> None:
        if not self._started:
            self.scheduler.start()
            self._started = True
        self.sync_schedule()

    def shutdown(self) -> None:
        if self._started:
            self.scheduler.shutdown(wait=False)
            self._started = False

    def sync_schedule(self) -> None:
        if not self._started:
            return
        if self.scheduler.get_job(DAILY_JOB_ID):
            self.scheduler.remove_job(DAILY_JOB_ID)

        if not settings.DAILY_REPORT_ENABLED:
            logger.info("Daily automated report scheduler is currently paused.")
            return

        hour, minute = self._parse_time(settings.DAILY_REPORT_TIME)
        tz = settings.DAILY_REPORT_TIMEZONE or "Europe/Rome"
        try:
            trigger = CronTrigger(hour=hour, minute=minute, timezone=tz)
            self.scheduler.add_job(
                self.run_scheduled_daily_report,
                trigger=trigger,
                id=DAILY_JOB_ID,
                replace_existing=True,
                misfire_grace_time=3600,
            )
            logger.info(f"Scheduled daily report at {hour:02d}:{minute:02d} ({tz}).")
        except Exception as e:
            logger.error(f"Failed to configure daily report cron trigger: {e}")

    def get_status(self) -> Dict[str, Any]:
        next_run = None
        if self._started:
            job = self.scheduler.get_job(DAILY_JOB_ID)
            if job and job.next_run_time:
                next_run = job.next_run_time.isoformat()

        return {
            "enabled": bool(settings.DAILY_REPORT_ENABLED),
            "time": settings.DAILY_REPORT_TIME or "09:00",
            "timezone": settings.DAILY_REPORT_TIMEZONE or "Europe/Rome",
            "europe_only": bool(settings.DAILY_REPORT_EUROPE_ONLY),
            "min_score": int(settings.DAILY_REPORT_MIN_SCORE or 70),
            "auto_sweep": bool(settings.DAILY_REPORT_AUTO_SWEEP),
            "next_run_iso": next_run,
            "scheduler_running": self._started,
        }

    def update_config(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        mapping = {
            "enabled": "DAILY_REPORT_ENABLED",
            "time": "DAILY_REPORT_TIME",
            "timezone": "DAILY_REPORT_TIMEZONE",
            "europe_only": "DAILY_REPORT_EUROPE_ONLY",
            "min_score": "DAILY_REPORT_MIN_SCORE",
            "auto_sweep": "DAILY_REPORT_AUTO_SWEEP",
        }
        updates: Dict[str, Any] = {}
        for k, sk in mapping.items():
            if k in payload and payload[k] is not None:
                updates[sk] = payload[k]
        if updates:
            save_runtime_overrides(updates)
            self.sync_schedule()
        return self.get_status()

    def build_digest_text(
        self,
        europe_only: Optional[bool] = None,
        min_score: Optional[int] = None,
        limit: int = 5,
        use_gemini_intro: bool = True,
    ) -> tuple[str, int]:
        eu_only = settings.DAILY_REPORT_EUROPE_ONLY if europe_only is None else europe_only
        score_min = settings.DAILY_REPORT_MIN_SCORE if min_score is None else min_score

        session = SyncSessionLocal()
        try:
            stmt = (
                select(Job, Evaluation)
                .join(Evaluation, Job.id == Evaluation.job_id)
                .where(Job.status != "rejected", Evaluation.match_score >= score_min)
            )
            if eu_only:
                stmt = stmt.where(Job.is_europe == True)  # noqa: E712

            stmt = stmt.order_by(desc(Evaluation.match_score), desc(Job.created_at)).limit(limit)
            rows = session.execute(stmt).all()

            # Fallback to global top matches if Europe-only has 0 yet
            scope_label = "Europa (Robótica & Physical AI)"
            if not rows and eu_only:
                stmt_global = (
                    select(Job, Evaluation)
                    .join(Evaluation, Job.id == Evaluation.job_id)
                    .where(Job.status != "rejected")
                    .order_by(desc(Evaluation.match_score), desc(Job.created_at))
                    .limit(limit)
                )
                rows = session.execute(stmt_global).all()
                scope_label = "Global + Europa (Top Matches)"

            today = datetime.now().strftime("%d/%m/%Y")
            if not rows:
                empty_msg = (
                    f"🤖 jsearch agent — Reporte Diario ({today})\n\n"
                    f"No hay vacantes nuevas con score ≥ {score_min}% en este momento. "
                    f"Ejecuta un nuevo barrido desde el Dashboard."
                )
                return empty_msg, 0

            lines: List[str] = [
                f"🤖 jsearch agent — Reporte Diario ({today})",
                f"📍 Foco: {scope_label} | Score mínimo: {score_min}%",
                "",
            ]

            job_briefs = []
            for idx, (job, ev) in enumerate(rows, start=1):
                eu_tag = "🇪🇺" if job.is_europe else "🌍"
                intern_tag = " [INTERNSHIP]" if job.is_internship else ""
                skills = ", ".join(ev.matched_skills[:4])
                lines.append(
                    f"{idx}. {eu_tag} {job.title}{intern_tag} — {job.company}\n"
                    f"   ⭐ Match: {ev.match_score}/100 | 📌 {job.location} ({job.location_type})\n"
                    f"   🧠 Skills: {skills}\n"
                    f"   🔗 {job.url}"
                )
                job_briefs.append(f"{job.title} @ {job.company} ({job.location}, {ev.match_score}%)")

            # Optional concise executive takeaway generated by Gemini
            if use_gemini_intro and gemini_service.is_configured():
                try:
                    summary = gemini_service.generate_text(
                        prompt=(
                            "Escribe un resumen ejecutivo de máximo 2 frases en español destacando "
                            "las mejores oportunidades de hoy para un estudiante de MSc en Robótica/Sistemas Ciberfísicos en Europa:\n"
                            + "\n".join(job_briefs[:5])
                        ),
                        temperature=0.3,
                    )
                    if summary:
                        lines.insert(2, f"✨ Resumen Gemini: {summary.strip()}\n")
                except Exception as e:
                    logger.debug(f"Skipping Gemini digest intro: {e}")

            lines.append("\n📊 Abre tu Dashboard en http://localhost:5173 para analizar o adaptar tu CV.")
            return "\n".join(lines), len(rows)
        finally:
            session.close()

    async def execute_and_send_report(
        self,
        trigger_type: str = "manual",
        run_sweep_first: Optional[bool] = None,
    ) -> Dict[str, Any]:
        should_sweep = settings.DAILY_REPORT_AUTO_SWEEP if run_sweep_first is None else run_sweep_first
        sweep_summary = None

        if should_sweep:
            try:
                from backend.agent.multi_agent import discovery_pipeline
                sweep_summary = await discovery_pipeline.run_sweep(
                    europe_only=settings.DAILY_REPORT_EUROPE_ONLY,
                    include_web_search=True,
                    max_new_jobs=20,
                )
            except Exception as e:
                logger.warning(f"Pre-report sweep failed (continuing with existing DB jobs): {e}")

        report_text, jobs_count = self.build_digest_text()
        delivery = await dispatcher.dispatch_report(report_text)

        # Log delivery
        session = SyncSessionLocal()
        try:
            log = ReportLog(
                trigger_type=trigger_type,
                channels_json=json.dumps(delivery["channels"]),
                jobs_included=jobs_count,
                report_preview=report_text[:3000],
                status=delivery["status"],
            )
            session.add(log)
            session.commit()
            log_id = log.id
        finally:
            session.close()

        return {
            "log_id": log_id,
            "trigger_type": trigger_type,
            "status": delivery["status"],
            "jobs_included": jobs_count,
            "channels": delivery["channels"],
            "sweep_summary": sweep_summary,
            "report_preview": report_text,
        }

    async def run_scheduled_daily_report(self) -> None:
        logger.info("Executing scheduled daily report run...")
        res = await self.execute_and_send_report(trigger_type="scheduled")
        logger.info(f"Scheduled daily report finished with status={res['status']}, jobs={res['jobs_included']}")

    def get_report_history(self, limit: int = 15) -> List[Dict[str, Any]]:
        session = SyncSessionLocal()
        try:
            rows = session.execute(
                select(ReportLog).order_by(desc(ReportLog.created_at)).limit(limit)
            ).scalars().all()
            out = []
            for r in rows:
                try:
                    ch = json.loads(r.channels_json or "{}")
                except Exception:
                    ch = {}
                out.append({
                    "id": r.id,
                    "trigger_type": r.trigger_type,
                    "status": r.status,
                    "jobs_included": r.jobs_included,
                    "channels": ch,
                    "report_preview": r.report_preview,
                    "created_at": r.created_at.isoformat(),
                })
            return out
        finally:
            session.close()

    @staticmethod
    def _parse_time(hhmm: str) -> tuple[int, int]:
        try:
            parts = (hhmm or "09:00").strip().split(":")
            h = max(0, min(23, int(parts[0])))
            m = max(0, min(59, int(parts[1])))
            return h, m
        except Exception:
            return 9, 0


daily_scheduler = DailyReportScheduler()
