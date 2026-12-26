import React, { useState } from "react";
import { 
  Building2, 
  MapPin, 
  ExternalLink, 
  MessageSquare, 
  Bookmark, 
  BookmarkCheck, 
  Trash2, 
  CheckCircle2, 
  AlertCircle,
  Sparkles,
  ArrowUpRight,
  Filter
} from "lucide-react";
import { Job } from "../types";

interface FeedViewProps {
  jobs: Job[];
  onOpenInChat: (job: Job) => void;
  onUpdateStatus: (jobId: number, status: string) => Promise<void>;
  onSelectJobForDetail: (job: Job) => void;
}

export const FeedView: React.FC<FeedViewProps> = ({
  jobs,
  onOpenInChat,
  onUpdateStatus,
  onSelectJobForDetail,
}) => {
  const [filterScore, setFilterScore] = useState<number>(70);
  const [activeDomain, setActiveDomain] = useState<string>("All");

  const domains = [
    "All",
    "Physical AI",
    "Mobile Robotics",
    "Control & Automation",
    "Agentic AI",
    "Embedded/Mechatronics",
  ];

  const filteredJobs = jobs
    .filter((j) => (j.evaluation?.match_score || 0) >= filterScore)
    .filter((j) => (activeDomain === "All" ? true : j.domain_category === activeDomain))
    .sort((a, b) => (b.evaluation?.match_score || 0) - (a.evaluation?.match_score || 0));

  const getScoreColor = (score: number) => {
    if (score >= 80) return "text-emerald-400 border-emerald-500/30 bg-emerald-500/10";
    if (score >= 60) return "text-amber-400 border-amber-500/30 bg-amber-500/10";
    return "text-slate-400 border-slate-700 bg-slate-800/40";
  };

  const getTierBadge = (tier: string) => {
    switch (tier) {
      case "Big Tech":
        return "bg-purple-500/15 text-purple-300 border-purple-500/30";
      case "High-Growth Startup":
        return "bg-cyan-500/15 text-cyan-300 border-cyan-500/30";
      case "Industrial Leader":
        return "bg-blue-500/15 text-blue-300 border-blue-500/30";
      default:
        return "bg-slate-800 text-slate-300 border-slate-700";
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      
      {/* Header & Quick Filter Bar */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-4 pb-4 border-b border-slate-800">
        <div>
          <h1 className="text-2xl font-black text-white tracking-tight flex items-center gap-2.5">
            <span>Radar de Vacantes Destacadas</span>
            <span className="px-2.5 py-0.5 text-xs font-mono font-semibold rounded-full bg-cyan-950 text-cyan-300 border border-cyan-800">
              {filteredJobs.length} encontradas
            </span>
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Filtradas por compatibilidad directa contra tu CV (<span className="text-slate-300 font-mono">data/cv.md</span>) y empresas de robótica / Physical AI.
          </p>
        </div>

        {/* Filter Controls */}
        <div className="flex flex-wrap items-center gap-3">
          <div className="flex items-center gap-2 bg-slate-900 border border-slate-800 px-3 py-1.5 rounded-lg text-xs">
            <Filter className="h-3.5 w-3.5 text-slate-400" />
            <span className="text-slate-400 font-medium">Match Mínimo:</span>
            <span className="font-mono text-cyan-400 font-bold">{filterScore}%</span>
            <input
              type="range"
              min="40"
              max="90"
              step="5"
              value={filterScore}
              onChange={(e) => setFilterScore(Number(e.target.value))}
              className="w-24 accent-cyan-400 cursor-pointer"
            />
          </div>

          <div className="flex items-center gap-1 overflow-x-auto max-w-full">
            {domains.slice(0, 4).map((d) => (
              <button
                key={d}
                onClick={() => setActiveDomain(d)}
                className={`px-2.5 py-1 text-xs rounded-md transition-all whitespace-nowrap ${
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
      </div>

      {/* Cards Grid */}
      {filteredJobs.length === 0 ? (
        <div className="py-20 text-center rounded-2xl border border-dashed border-slate-800 bg-slate-900/30">
          <Sparkles className="h-10 w-10 text-slate-600 mx-auto mb-3" />
          <h3 className="text-base font-bold text-slate-300">No hay ofertas con score ≥ {filterScore}%</h3>
          <p className="text-xs text-slate-500 mt-1">Baja el umbral de match o ejecuta un nuevo barrido de ATS boards.</p>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-5">
          {filteredJobs.map((job) => {
            const score = job.evaluation?.match_score || 50;
            const isSaved = job.status === "saved";
            const isDiscarded = job.status === "rejected";

            if (isDiscarded) return null;

            return (
              <div
                key={job.id}
                className="group relative flex flex-col justify-between rounded-xl border border-slate-800/80 bg-slate-900/60 p-5 hover:border-slate-700 hover:bg-slate-900 transition-all shadow-sm hover:shadow-xl hover:shadow-cyan-950/20"
              >
                <div>
                  {/* Top Header: Company, Tier, Score */}
                  <div className="flex items-start justify-between gap-3">
                    <div className="space-y-1">
                      <div className="flex items-center gap-2">
                        <span className="text-xs font-bold text-slate-400 flex items-center gap-1">
                          <Building2 className="h-3 w-3 text-slate-500" />
                          {job.company}
                        </span>
                        <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full border ${getTierBadge(job.company_tier)}`}>
                          {job.company_tier}
                        </span>
                      </div>
                      <h2 
                        onClick={() => onSelectJobForDetail(job)}
                        className="text-base font-bold text-white group-hover:text-cyan-300 transition-colors line-clamp-2 cursor-pointer leading-snug"
                        title={job.title}
                      >
                        {job.title}
                      </h2>
                    </div>

                    {/* Match Score Badge */}
                    <div className={`flex flex-col items-center justify-center h-12 w-12 rounded-xl border font-mono font-black ${getScoreColor(score)}`}>
                      <span className="text-base leading-none">{score}</span>
                      <span className="text-[9px] uppercase tracking-wider font-semibold opacity-80">Match</span>
                    </div>
                  </div>

                  {/* Location & Modality */}
                  <div className="flex items-center gap-3 mt-3 text-xs text-slate-400">
                    <span className="flex items-center gap-1">
                      <MapPin className="h-3 w-3 text-slate-500" />
                      {job.location}
                    </span>
                    <span className="px-1.5 py-0.5 rounded bg-slate-800/80 text-[10px] text-slate-300 font-mono">
                      {job.location_type}
                    </span>
                  </div>

                  {/* Reasoning Summary */}
                  <p className="mt-3 text-xs text-slate-300/90 leading-relaxed bg-slate-950/60 p-3 rounded-lg border border-slate-800/60 line-clamp-3">
                    {job.evaluation?.reasoning_summary || "Oferta recolectada y procesada por jsearch agent."}
                  </p>

                  {/* Skills Chips */}
                  <div className="mt-3.5 space-y-1.5">
                    {job.evaluation?.matched_skills && job.evaluation.matched_skills.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {job.evaluation.matched_skills.slice(0, 4).map((skill, idx) => (
                          <span
                            key={idx}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[11px] font-medium bg-emerald-950/70 text-emerald-300 border border-emerald-800/60"
                          >
                            <CheckCircle2 className="h-2.5 w-2.5" />
                            {skill}
                          </span>
                        ))}
                      </div>
                    )}

                    {job.evaluation?.missing_skills && job.evaluation.missing_skills.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {job.evaluation.missing_skills.slice(0, 2).map((skill, idx) => (
                          <span
                            key={idx}
                            className="inline-flex items-center gap-1 px-2 py-0.5 rounded-md text-[10px] font-medium bg-slate-800/80 text-slate-400 border border-slate-700/60"
                          >
                            <AlertCircle className="h-2.5 w-2.5 text-amber-500/70" />
                            {skill}
                          </span>
                        ))}
                      </div>
                    )}
                  </div>
                </div>

                {/* Bottom Action Buttons */}
                <div className="mt-5 pt-3.5 border-t border-slate-800/80 flex items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <button
                      onClick={() => onUpdateStatus(job.id, isSaved ? "new" : "saved")}
                      title={isSaved ? "Quitar de favoritos" : "Guardar favorito"}
                      className={`p-2 rounded-lg border text-xs transition-colors ${
                        isSaved
                          ? "bg-amber-500/20 text-amber-300 border-amber-500/40"
                          : "bg-slate-800/50 text-slate-400 hover:text-amber-300 border-slate-800 hover:border-slate-700"
                      }`}
                    >
                      {isSaved ? <BookmarkCheck className="h-4 w-4" /> : <Bookmark className="h-4 w-4" />}
                    </button>

                    <button
                      onClick={() => onUpdateStatus(job.id, "rejected")}
                      title="Descartar posición"
                      className="p-2 rounded-lg bg-slate-800/50 text-slate-400 hover:text-rose-400 border border-slate-800 hover:border-slate-700 text-xs transition-colors"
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
                      <span>Analizar en Chat</span>
                    </button>

                    <a
                      href={job.url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="p-2 rounded-lg bg-slate-800/70 text-slate-300 hover:text-white border border-slate-700/60 text-xs transition-colors"
                      title="Ver oferta original"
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

