import React, { useEffect, useState } from "react";
import {
  X,
  Building2,
  MapPin,
  ExternalLink,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  Sparkles,
  Copy,
  Check,
  FileText,
  Award,
} from "lucide-react";
import { Job } from "../types";
import { tailorCV } from "../api/client";

interface JobDetailDrawerProps {
  job: Job | null;
  onClose: () => void;
  onUpdateStatus: (jobId: number, status: string) => Promise<void>;
  onOpenInChat: (job: Job) => void;
}

export const JobDetailDrawer: React.FC<JobDetailDrawerProps> = ({
  job,
  onClose,
  onUpdateStatus,
  onOpenInChat,
}) => {
  const [activeTab, setActiveTab] = useState<"analysis" | "description" | "tailor">("analysis");
  const [tailorResult, setTailorResult] = useState<string | null>(null);
  const [isTailoring, setIsTailoring] = useState(false);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    setTailorResult(null);
    setActiveTab("analysis");
  }, [job?.id]);

  if (!job) return null;
  const score = job.evaluation?.match_score || 50;

  const handleRunTailor = async () => {
    setIsTailoring(true);
    try {
      const data = await tailorCV(job.id);
      setTailorResult(data.result);
    } finally {
      setIsTailoring(false);
    }
  };

  const handleCopy = () => {
    if (!tailorResult) return;
    navigator.clipboard.writeText(tailorResult);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 bg-black/65 backdrop-blur-sm flex justify-end">
      <div className="w-full max-w-2xl bg-[#0d1322] border-l border-slate-800 h-full flex flex-col shadow-2xl">
        {/* Header */}
        <div className="p-6 border-b border-slate-800 bg-slate-950/90 flex items-start justify-between gap-4">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center gap-2">
              <span className="text-xs font-bold text-slate-300 flex items-center gap-1">
                <Building2 className="h-3.5 w-3.5 text-slate-500" />
                {job.company}
              </span>
              {job.is_europe && (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-cyan-500/15 text-cyan-300 border border-cyan-500/30">
                  🇪🇺 {job.country_region}
                </span>
              )}
              {job.is_internship && (
                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-sky-500/15 text-sky-300 border border-sky-500/30">
                  🎓 Internship
                </span>
              )}
            </div>
            <h2 className="text-lg font-extrabold text-white leading-snug">{job.title}</h2>
            <div className="flex items-center gap-2.5 text-xs text-slate-400">
              <span className="flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-slate-500" />
                {job.location} ({job.location_type})
              </span>
              <span>·</span>
              <span className="font-mono text-slate-500">ID #{job.id}</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="flex flex-col items-center justify-center h-14 w-14 rounded-2xl border border-cyan-500/30 bg-cyan-500/10 font-mono font-black text-cyan-300">
              <span className="text-lg leading-none">{score}</span>
              <span className="text-[9px] uppercase opacity-80">Match</span>
            </div>
            <button onClick={onClose} className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800">
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Status Bar */}
        <div className="px-6 py-3 bg-slate-900/90 border-b border-slate-800 flex flex-wrap items-center justify-between gap-2 text-xs">
          <div className="flex items-center gap-2">
            <span className="text-slate-400">Estado:</span>
            <select
              value={job.status}
              onChange={(e) => onUpdateStatus(job.id, e.target.value)}
              className="bg-slate-950 border border-slate-800 text-cyan-300 font-mono font-semibold px-2.5 py-1 rounded-lg"
            >
              <option value="new">Nueva</option>
              <option value="saved">Guardada</option>
              <option value="applied">Aplicada</option>
              <option value="interviewing">Entrevista</option>
              <option value="rejected">Descartada</option>
            </select>
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                onOpenInChat(job);
                onClose();
              }}
              className="px-3 py-1.5 rounded-lg bg-cyan-950 text-cyan-300 border border-cyan-800 hover:bg-cyan-900 font-semibold"
            >
              Abrir en Multi-Agente
            </button>
            <a
              href={job.url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 text-slate-200 hover:text-white border border-slate-700"
            >
              Ver Oferta
              <ExternalLink className="h-3 w-3" />
            </a>
          </div>
        </div>

        {/* Tabs */}
        <div className="flex border-b border-slate-800 bg-slate-950 px-6 gap-6 text-xs">
          {(
            [
              ["analysis", "Análisis Gemini", Award],
              ["description", "Descripción", FileText],
              ["tailor", "Adaptar CV", Sparkles],
            ] as const
          ).map(([id, label, Icon]) => (
            <button
              key={id}
              onClick={() => setActiveTab(id)}
              className={`py-3 font-bold border-b-2 flex items-center gap-1.5 transition-all ${
                activeTab === id ? "border-cyan-400 text-cyan-300" : "border-transparent text-slate-400 hover:text-slate-200"
              }`}
            >
              <Icon className="h-3.5 w-3.5" />
              {label}
            </button>
          ))}
        </div>

        {/* Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {activeTab === "analysis" && (
            <>
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-2">
                <div className="flex items-center justify-between text-xs">
                  <span className="font-bold text-slate-200 flex items-center gap-1.5">
                    <Sparkles className="h-4 w-4 text-sky-400" />
                    Veredicto Técnico
                  </span>
                  <span className="font-mono text-[10px] text-slate-500">
                    evaluado por: {job.evaluation?.evaluated_by || "gemini"}
                  </span>
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">
                  {job.evaluation?.reasoning_summary}
                </p>
                <div className="text-[11px] text-slate-400 pt-1 flex gap-4">
                  <span>Seniority: <strong className="text-white">{job.evaluation?.seniority_fit}</strong></span>
                  <span>Dominio: <strong className="text-white">{job.domain_category}</strong></span>
                </div>
              </div>

              <div className="space-y-2">
                <div className="text-xs font-bold text-emerald-400 flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4" />
                  Skills Coincidentes
                </div>
                <div className="flex flex-wrap gap-2">
                  {job.evaluation?.matched_skills?.map((s, i) => (
                    <span key={i} className="px-2.5 py-1 rounded-lg text-xs bg-emerald-950/60 text-emerald-300 border border-emerald-800/60">
                      {s}
                    </span>
                  ))}
                </div>
              </div>

              {!!job.evaluation?.missing_skills?.length && (
                <div className="space-y-2">
                  <div className="text-xs font-bold text-amber-400 flex items-center gap-1.5">
                    <AlertCircle className="h-4 w-4" />
                    Skills Faltantes o a Reforzar
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {job.evaluation.missing_skills.map((s, i) => (
                      <span key={i} className="px-2.5 py-1 rounded-lg text-xs bg-amber-950/40 text-amber-300 border border-amber-800/50">
                        {s}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {!!job.evaluation?.red_flags?.length && (
                <div className="p-3.5 rounded-xl border border-rose-900/60 bg-rose-950/20 space-y-1">
                  <div className="text-xs font-bold text-rose-400 flex items-center gap-1.5">
                    <AlertTriangle className="h-4 w-4" />
                    Red Flags
                  </div>
                  <ul className="list-disc list-inside text-xs text-rose-200/80 space-y-0.5">
                    {job.evaluation.red_flags.map((rf, i) => (
                      <li key={i}>{rf}</li>
                    ))}
                  </ul>
                </div>
              )}
            </>
          )}

          {activeTab === "description" && (
            <div className="text-xs text-slate-300 leading-relaxed whitespace-pre-line p-4 rounded-xl border border-slate-800 bg-slate-900/40">
              {job.description}
            </div>
          )}

          {activeTab === "tailor" && (
            <div className="space-y-4">
              {!tailorResult ? (
                <div className="p-6 rounded-xl border border-dashed border-slate-800 bg-slate-900/30 text-center space-y-3">
                  <Sparkles className="h-8 w-8 text-sky-400 mx-auto" />
                  <h3 className="text-sm font-bold text-white">Adaptación de CV con Google Gemini</h3>
                  <p className="text-xs text-slate-400 max-w-md mx-auto">
                    Gemini cruzará los requisitos de {job.company} contra tu experiencia en Robot.com, AROL/LangGraph, ROS2/Micro-ROS y Politecnico di Torino.
                  </p>
                  <button
                    onClick={handleRunTailor}
                    disabled={isTailoring}
                    className="px-4 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 disabled:bg-slate-800 text-slate-950 font-bold text-xs"
                  >
                    {isTailoring ? "Generando con Gemini..." : "Generar Plan de CV"}
                  </button>
                </div>
              ) : (
                <>
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-cyan-400">Plan Personalizado</span>
                    <button
                      onClick={handleCopy}
                      className="flex items-center gap-1.5 text-xs bg-slate-800 border border-slate-700 px-3 py-1.5 rounded-lg text-slate-200"
                    >
                      {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                      {copied ? "Copiado" : "Copiar"}
                    </button>
                  </div>
                  <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 text-xs text-slate-200 whitespace-pre-line leading-relaxed">
                    {tailorResult}
                  </div>
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
