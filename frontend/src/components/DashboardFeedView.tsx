import React, { useState } from "react";
import {
  Building2,
  MapPin,
  MessageSquare,
  Bookmark,
  BookmarkCheck,
  Trash2,
  CheckCircle2,
  AlertCircle,
  Sparkles,
  ArrowUpRight,
  Globe,
  Search,
  GraduationCap,
  TrendingUp,
  Briefcase,
  Loader2,
} from "lucide-react";
import { DashboardStats, Job } from "../types";
import { runLiveWebSearch } from "../api/client";

interface DashboardFeedProps {
  jobs: Job[];
  stats: DashboardStats | null;
  onOpenInChat: (job: Job) => void;
  onUpdateStatus: (jobId: number, status: string) => Promise<void>;
  onSelectJobForDetail: (job: Job) => void;
  onRefreshAll: () => Promise<void>;
  onNotify: (msg: string) => void;
}

export const DashboardFeedView: React.FC<DashboardFeedProps> = ({
  jobs,
  stats,
  onOpenInChat,
  onUpdateStatus,
  onSelectJobForDetail,
  onRefreshAll,
  onNotify,
}) => {
  const [europeOnly, setEuropeOnly] = useState<boolean>(true);
  const [internshipsOnly, setInternshipsOnly] = useState<boolean>(false);
  const [minScore, setMinScore] = useState<number>(65);
  const [activeDomain, setActiveDomain] = useState<string>("All");

  // Live Internet Search bar state
  const [webQuery, setWebQuery] = useState<string>("");
  const [webLocation, setWebLocation] = useState<string>("Europe");
  const [isSearchingWeb, setIsSearchingWeb] = useState<boolean>(false);

  const domains = [
    "All",
    "Physical AI",
    "Mobile Robotics",
    "Control & Automation",
    "Agentic AI",
    "Embedded/Mechatronics",
  ];

  const handleLiveWebSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!webQuery.trim() || isSearchingWeb) return;
    setIsSearchingWeb(true);
    try {
      await runLiveWebSearch(webQuery.trim(), webLocation, 6);
      onNotify(`Búsqueda en internet completada para "${webQuery}". Dashboard actualizado.`);
      setWebQuery("");
      await onRefreshAll();
    } catch (err: any) {
      onNotify(`Error en búsqueda web: ${err.message}`);
    } finally {
      setIsSearchingWeb(false);
    }
  };

  const filteredJobs = jobs
    .filter((j) => j.status !== "rejected")
    .filter((j) => (europeOnly ? j.is_europe : true))
    .filter((j) => (internshipsOnly ? j.is_internship : true))
    .filter((j) => (j.evaluation?.match_score || 0) >= minScore)
    .filter((j) => (activeDomain === "All" ? true : j.domain_category === activeDomain))
    .sort((a, b) => {
      if (a.is_europe !== b.is_europe) return a.is_europe ? -1 : 1;
      return (b.evaluation?.match_score || 0) - (a.evaluation?.match_score || 0);
    });

  const getScoreStyle = (score: number) => {
    if (score >= 80) return "text-emerald-300 border-emerald-500/40 bg-emerald-500/10";
    if (score >= 65) return "text-amber-300 border-amber-500/40 bg-amber-500/10";
    return "text-slate-400 border-slate-700 bg-slate-800/40";
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-7 space-y-6">
      {/* KPI Cards */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-4 flex items-center justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              Vacantes Europa 🇪🇺
            </div>
            <div className="text-2xl font-black text-white mt-1 font-mono">
              {stats?.europe_jobs ?? jobs.filter((j) => j.is_europe && j.status !== "rejected").length}
            </div>
            <div className="text-[11px] text-cyan-400 mt-0.5">
              de {stats?.total_jobs ?? jobs.length} totales
            </div>
          </div>
          <div className="h-10 w-10 rounded-xl bg-cyan-500/10 border border-cyan-500/20 flex items-center justify-center text-cyan-400">
            <Globe className="h-5 w-5" />
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-4 flex items-center justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              Alto Match (≥80%)
            </div>
            <div className="text-2xl font-black text-emerald-300 mt-1 font-mono">
              {stats?.high_match_jobs ?? 0}
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">
              Promedio: {stats?.avg_match_score ?? 0}%
            </div>
          </div>
          <div className="h-10 w-10 rounded-xl bg-emerald-500/10 border border-emerald-500/20 flex items-center justify-center text-emerald-400">
            <TrendingUp className="h-5 w-5" />
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-4 flex items-center justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              Internships / Thesis
            </div>
            <div className="text-2xl font-black text-sky-300 mt-1 font-mono">
              {stats?.internship_jobs ?? 0}
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">MSc & Working Student</div>
          </div>
          <div className="h-10 w-10 rounded-xl bg-sky-500/10 border border-sky-500/20 flex items-center justify-center text-sky-400">
            <GraduationCap className="h-5 w-5" />
          </div>
        </div>

        <div className="rounded-2xl border border-slate-800/80 bg-slate-900/60 p-4 flex items-center justify-between">
          <div>
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              En Seguimiento
            </div>
            <div className="text-2xl font-black text-amber-300 mt-1 font-mono">
              {stats?.saved_or_applied ?? 0}
            </div>
            <div className="text-[11px] text-slate-400 mt-0.5">Guardadas / Aplicadas</div>
          </div>
          <div className="h-10 w-10 rounded-xl bg-amber-500/10 border border-amber-500/20 flex items-center justify-center text-amber-400">
            <Briefcase className="h-5 w-5" />
          </div>
        </div>
      </div>

      {/* Live Internet Job Search Strip */}
      <form
        onSubmit={handleLiveWebSearch}
        className="rounded-2xl border border-cyan-500/25 bg-gradient-to-r from-slate-900/90 via-cyan-950/20 to-slate-900/90 p-4 flex flex-col md:flex-row items-stretch md:items-center gap-3"
      >
        <div className="flex items-center gap-2 text-xs font-bold text-cyan-300 shrink-0">
          <Globe className="h-4 w-4" />
          <span>Buscar en Internet:</span>
        </div>
        <div className="relative flex-1">
          <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-500" />
          <input
            type="text"
            value={webQuery}
            onChange={(e) => setWebQuery(e.target.value)}
            placeholder="Ej: Robotics Intern ROS2, Physical AI Engineer, Autonomous Control C++..."
            disabled={isSearchingWeb}
            className="w-full pl-9 pr-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-100 focus:outline-none focus:border-cyan-500"
          />
        </div>
        <select
          value={webLocation}
          onChange={(e) => setWebLocation(e.target.value)}
          className="bg-slate-950 border border-slate-800 rounded-xl px-3 py-2 text-xs text-slate-200 focus:outline-none focus:border-cyan-500"
        >
          <option value="Europe">Toda Europa 🇪🇺</option>
          <option value="Italy">Italia (Turín / Milán)</option>
          <option value="Switzerland">Suiza (Zúrich / Lausana)</option>
          <option value="Germany">Alemania (Múnich / Berlín)</option>
          <option value="United Kingdom">Reino Unido (Londres)</option>
          <option value="Netherlands">Países Bajos</option>
          <option value="France">Francia (París)</option>
          <option value="Remote Europe">Remoto Europa</option>
        </select>
        <button
          type="submit"
          disabled={isSearchingWeb || !webQuery.trim()}
          className="flex items-center justify-center gap-2 px-4 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 disabled:bg-slate-800 disabled:text-slate-500 text-slate-950 font-bold text-xs transition-all shrink-0"
        >
          {isSearchingWeb ? (
            <>
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              Evaluando con Gemini...
            </>
          ) : (
            <>
              <Sparkles className="h-3.5 w-3.5" />
              Buscar & Evaluar
            </>
          )}
        </button>
      </form>

      {/* Filter Pills Bar */}
      <div className="flex flex-wrap items-center justify-between gap-3 pb-3 border-b border-slate-800/80">
        <div className="flex flex-wrap items-center gap-2">
          <button
            onClick={() => setEuropeOnly(!europeOnly)}
            className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition-all ${
              europeOnly
                ? "bg-cyan-500/20 text-cyan-200 border-cyan-500/50"
                : "bg-slate-900 text-slate-400 border-slate-800 hover:text-slate-200"
            }`}
          >
            🇪🇺 Solo Europa
          </button>

          <button
            onClick={() => setInternshipsOnly(!internshipsOnly)}
            className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition-all ${
              internshipsOnly
                ? "bg-sky-500/20 text-sky-200 border-sky-500/50"
                : "bg-slate-900 text-slate-400 border-slate-800 hover:text-slate-200"
            }`}
          >
            🎓 Internships / Student
          </button>

          <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-xl text-xs">
            <span className="text-slate-400">Match ≥</span>
            <span className="font-mono font-bold text-cyan-400">{minScore}%</span>
            <input
              type="range"
              min="30"
              max="90"
              step="5"
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              className="w-20 accent-cyan-400 cursor-pointer"
            />
          </div>
        </div>

        <div className="flex items-center gap-1 overflow-x-auto max-w-full">
          {domains.map((d) => (
            <button
              key={d}
              onClick={() => setActiveDomain(d)}
              className={`px-2.5 py-1 text-xs rounded-lg transition-all whitespace-nowrap ${
                activeDomain === d
                  ? "bg-slate-800 text-cyan-300 font-semibold border border-cyan-500/40"
                  : "text-slate-400 hover:text-slate-200"
              }`}
            >
              {d}
            </button>
          ))}
        </div>
      </div>

      {/* Results Header */}
      <div className="flex items-center justify-between text-xs text-slate-400">
        <span>
          Mostrando <strong className="text-white font-mono">{filteredJobs.length}</strong> oportunidades ordenadas por afinidad con tu CV
        </span>
        {europeOnly && (
          <button
            onClick={() => setEuropeOnly(false)}
            className="text-cyan-400 hover:underline"
          >
            Ver también laboratorios globales (USA/Global)
          </button>
        )}
      </div>

      {/* Cards Grid */}
      {filteredJobs.length === 0 ? (
        <div className="py-16 text-center rounded-2xl border border-dashed border-slate-800 bg-slate-900/30 space-y-2">
          <Sparkles className="h-9 w-9 text-slate-600 mx-auto" />
          <h3 className="text-sm font-bold text-slate-300">
            No hay ofertas con estos filtros activos
          </h3>
          <p className="text-xs text-slate-500">
            Prueba bajar el Match Mínimo, desactivar un filtro o pulsar{" "}
            <strong className="text-cyan-400">Barrido Europa</strong> arriba.
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredJobs.map((job) => {
            const score = job.evaluation?.match_score || 50;
            const isSaved = job.status === "saved";

            return (
              <div
                key={job.id}
                className="group flex flex-col justify-between rounded-2xl border border-slate-800/80 bg-slate-900/60 p-5 hover:border-cyan-500/40 hover:bg-slate-900 transition-all shadow-sm hover:shadow-xl hover:shadow-cyan-950/20"
              >
                <div>
                  {/* Top Row */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="space-y-1.5 min-w-0">
                      <div className="flex flex-wrap items-center gap-1.5">
                        <span className="text-xs font-bold text-slate-300 flex items-center gap-1">
                          <Building2 className="h-3 w-3 text-slate-500" />
                          {job.company}
                        </span>
                        {job.is_europe && (
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                            🇪🇺 {job.country_region}
                          </span>
                        )}
                        {job.is_internship && (
                          <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-500/30">
                            🎓 Intern
                          </span>
                        )}
                      </div>

                      <h2
                        onClick={() => onSelectJobForDetail(job)}
                        className="text-sm sm:text-base font-bold text-white group-hover:text-cyan-300 transition-colors line-clamp-2 cursor-pointer leading-snug"
                      >
                        {job.title}
                      </h2>
                    </div>

                    <div
                      className={`shrink-0 flex flex-col items-center justify-center h-12 w-12 rounded-xl border font-mono font-black ${getScoreStyle(
                        score
                      )}`}
                    >
                      <span className="text-base leading-none">{score}</span>
                      <span className="text-[9px] uppercase font-semibold opacity-80">Match</span>
                    </div>
                  </div>

                  {/* Location + Domain */}
                  <div className="flex flex-wrap items-center gap-2 mt-3 text-xs text-slate-400">
                    <span className="flex items-center gap-1 truncate max-w-[200px]">
                      <MapPin className="h-3 w-3 text-slate-500 shrink-0" />
                      {job.location}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-800/80 text-[10px] text-slate-300 font-mono">
                      {job.location_type}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-950 border border-slate-800 text-[10px] text-slate-400 font-mono">
                      {job.domain_category}
                    </span>
                  </div>

                  {/* Summary */}
                  <p className="mt-3 text-xs text-slate-300/90 leading-relaxed bg-slate-950/60 p-3 rounded-xl border border-slate-800/60 line-clamp-3">
                    {job.evaluation?.reasoning_summary || "Vacante analizada por jsearch agent v2."}
                  </p>

                  {/* Skills */}
                  <div className="mt-3 flex flex-wrap gap-1.5">
                    {job.evaluation?.matched_skills?.slice(0, 4).map((skill, i) => (
                      <span
                        key={i}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-emerald-950/70 text-emerald-300 border border-emerald-800/60"
                      >
                        <CheckCircle2 className="h-2.5 w-2.5" />
                        {skill}
                      </span>
                    ))}
                    {job.evaluation?.missing_skills?.slice(0, 1).map((skill, i) => (
                      <span
                        key={`m-${i}`}
                        className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-medium bg-slate-800/70 text-slate-400 border border-slate-700/60"
                      >
                        <AlertCircle className="h-2.5 w-2.5 text-amber-400/70" />
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>

                {/* Actions */}
                <div className="mt-4 pt-3 border-t border-slate-800/80 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={() => onUpdateStatus(job.id, isSaved ? "new" : "saved")}
                      title={isSaved ? "Quitar favorito" : "Guardar favorito"}
                      className={`p-2 rounded-lg border transition-colors ${
                        isSaved
                          ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
                          : "bg-slate-800/50 text-slate-400 hover:text-amber-300 border-slate-800"
                      }`}
                    >
                      {isSaved ? <BookmarkCheck className="h-4 w-4" /> : <Bookmark className="h-4 w-4" />}
                    </button>
                    <button
                      onClick={() => onUpdateStatus(job.id, "rejected")}
                      title="Descartar"
                      className="p-2 rounded-lg bg-slate-800/50 text-slate-400 hover:text-rose-400 border border-slate-800 transition-colors"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>

                  <div className="flex items-center gap-2">
                    <button
                      onClick={() => onOpenInChat(job)}
                      className="flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-cyan-950/70 text-cyan-300 border border-cyan-800/60 hover:bg-cyan-900/60 text-xs font-semibold transition-all"
                    >
                      <MessageSquare className="h-3.5 w-3.5" />
                      Chat
                    </button>
                    <a
                      href={job.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      title="Ver oferta original"
                      className="p-2 rounded-lg bg-slate-800/70 text-slate-300 hover:text-white border border-slate-700/60 transition-colors"
                    >
                      <ArrowUpRight className="h-4 w-4" />
                    </a>
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
};
