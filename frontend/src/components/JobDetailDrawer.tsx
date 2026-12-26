import React, { useState } from "react";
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
  Layers, 
  Award 
} from "lucide-react";
import { Job } from "../types";
import { tailorCV } from "../api/client";

interface DrawerProps {
  job: Job | null;
  onClose: () => void;
  onUpdateStatus: (jobId: number, status: string) => Promise<void>;
  onOpenInChat: (job: Job) => void;
}

export const JobDetailDrawer: React.FC<DrawerProps> = ({
  job,
  onClose,
  onUpdateStatus,
  onOpenInChat,
}) => {
  const [activeTab, setActiveTab] = useState<"analysis" | "description" | "tailor">("analysis");
  const [tailorResult, setTailorResult] = useState<string | null>(null);
  const [isTailoring, setIsTailoring] = useState(false);
  const [copied, setCopied] = useState(false);

  if (!job) return null;

  const score = job.evaluation?.match_score || 50;

  const handleRunTailor = async () => {
    setIsTailoring(true);
    try {
      const data = await tailorCV(job.id);
      setTailorResult(data.result);
    } catch (err) {
      console.error("Error tailoring CV:", err);
    } finally {
      setIsTailoring(false);
    }
  };

  const handleCopyTailor = () => {
    if (!tailorResult) return;
    navigator.clipboard.writeText(tailorResult);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  return (
    <div className="fixed inset-0 z-50 overflow-hidden bg-black/60 backdrop-blur-sm flex justify-end transition-opacity">
      <div 
        className="w-full max-w-2xl bg-[#0d1322] border-l border-slate-800 h-full flex flex-col shadow-2xl overflow-hidden animate-in slide-in-from-right duration-200"
      >
        
        {/* Header */}
        <div className="p-6 border-b border-slate-800 bg-slate-950/80 flex items-start justify-between gap-4">
          <div className="space-y-1">
            <div className="flex items-center gap-2">
              <span className="text-xs font-bold text-slate-400 flex items-center gap-1">
                <Building2 className="h-3.5 w-3.5 text-slate-500" />
                {job.company}
              </span>
              <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-slate-800 text-slate-300 border border-slate-700">
                {job.company_tier}
              </span>
              <span className="text-[10px] font-mono px-2 py-0.5 rounded bg-cyan-950 text-cyan-300 border border-cyan-800">
                {job.domain_category}
              </span>
            </div>
            <h2 className="text-lg font-extrabold text-white leading-tight">
              {job.title}
            </h2>
            <div className="flex items-center gap-3 text-xs text-slate-400 pt-1">
              <span className="flex items-center gap-1">
                <MapPin className="h-3.5 w-3.5 text-slate-500" />
                {job.location} ({job.location_type})
              </span>
              <span>•</span>
              <span className="font-mono text-slate-500">ID #{job.id}</span>
            </div>
          </div>

          <div className="flex items-center gap-3">
            <div className="flex flex-col items-center justify-center h-14 w-14 rounded-2xl border border-cyan-500/30 bg-cyan-500/10 font-mono font-black text-cyan-300">
              <span className="text-lg leading-none">{score}</span>
              <span className="text-[9px] uppercase tracking-wider font-semibold opacity-80">Match</span>
            </div>
            <button
              onClick={onClose}
              className="p-2 rounded-xl text-slate-400 hover:text-white hover:bg-slate-800 transition-colors"
            >
              <X className="h-5 w-5" />
            </button>
          </div>
        </div>

        {/* Application Status & Quick Actions Bar */}
        <div className="px-6 py-3 bg-slate-900/90 border-b border-slate-800 flex items-center justify-between text-xs">
          <div className="flex items-center gap-2">
            <span className="text-slate-400 font-medium">Estado de Postulación:</span>
            <select
              value={job.status}
              onChange={(e) => onUpdateStatus(job.id, e.target.value)}
              className="bg-slate-950 border border-slate-800 text-cyan-300 font-semibold font-mono px-2.5 py-1 rounded-lg focus:outline-none focus:border-cyan-500 cursor-pointer"
            >
              <option value="new">Nueva</option>
              <option value="saved">Guardada / Favorito</option>
              <option value="applied">Aplicada</option>
              <option value="interviewing">En Proceso / Entrevista</option>
              <option value="rejected">Descartada</option>
            </select>
          </div>

          <div className="flex items-center gap-2">
            <button
              onClick={() => {
                onOpenInChat(job);
                onClose();
              }}
              className="px-3 py-1.5 rounded-lg bg-cyan-950 text-cyan-300 border border-cyan-800 hover:bg-cyan-900 text-xs font-semibold transition-all"
            >
              Abrir en Chat
            </button>
            <a
              href={job.url}
              target="_blank"
              rel="noopener noreferrer"
              className="flex items-center gap-1 px-3 py-1.5 rounded-lg bg-slate-800 text-slate-200 hover:text-white border border-slate-700 text-xs font-medium transition-all"
            >
              <span>Ver Oferta</span>
              <ExternalLink className="h-3 w-3" />
            </a>
          </div>
        </div>

        {/* Navigation Tabs */}
        <div className="flex border-b border-slate-800 bg-slate-950 px-6 gap-6 text-xs">
          <button
            onClick={() => setActiveTab("analysis")}
            className={`py-3 font-bold border-b-2 transition-all flex items-center gap-2 ${
              activeTab === "analysis"
                ? "border-cyan-400 text-cyan-300"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <Award className="h-3.5 w-3.5" />
            Análisis de Ajuste
          </button>
          <button
            onClick={() => setActiveTab("description")}
            className={`py-3 font-bold border-b-2 transition-all flex items-center gap-2 ${
              activeTab === "description"
                ? "border-cyan-400 text-cyan-300"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <FileText className="h-3.5 w-3.5" />
            Descripción Completa
          </button>
          <button
            onClick={() => setActiveTab("tailor")}
            className={`py-3 font-bold border-b-2 transition-all flex items-center gap-2 ${
              activeTab === "tailor"
                ? "border-cyan-400 text-cyan-300"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <Sparkles className="h-3.5 w-3.5 text-cyan-400" />
            Adaptar CV (Tailor)
          </button>
        </div>

        {/* Content Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-6">
          
          {/* TAB 1: ANALYSIS */}
          {activeTab === "analysis" && (
            <div className="space-y-6">
              
              {/* Reasoning Summary Card */}
              <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 space-y-2">
                <div className="text-xs font-bold text-slate-300 flex items-center gap-1.5">
                  <Sparkles className="h-4 w-4 text-cyan-400" />
                  <span>Veredicto Técnico del Agente</span>
                </div>
                <p className="text-xs text-slate-300 leading-relaxed">
                  {job.evaluation?.reasoning_summary || "Sin análisis generado."}
                </p>
                <div className="text-[11px] text-slate-400 pt-1 flex items-center gap-4">
                  <span>Seniority Fit: <strong className="text-white">{job.evaluation?.seniority_fit || "Entry/Junior"}</strong></span>
                  <span>Categoría: <strong className="text-white">{job.domain_category}</strong></span>
                </div>
              </div>

              {/* Matched Skills */}
              <div className="space-y-2">
                <div className="text-xs font-bold text-emerald-400 flex items-center gap-1.5">
                  <CheckCircle2 className="h-4 w-4" />
                  <span>Habilidades Coincidentes con tu CV ({job.evaluation?.matched_skills.length || 0})</span>
                </div>
                <div className="flex flex-wrap gap-2">
                  {job.evaluation?.matched_skills.map((skill, idx) => (
                    <span
                      key={idx}
                      className="px-2.5 py-1 rounded-lg text-xs font-medium bg-emerald-950/60 text-emerald-300 border border-emerald-800/60"
                    >
                      {skill}
                    </span>
                  ))}
                </div>
              </div>

              {/* Missing Skills */}
              {job.evaluation?.missing_skills && job.evaluation.missing_skills.length > 0 && (
                <div className="space-y-2">
                  <div className="text-xs font-bold text-amber-400 flex items-center gap-1.5">
                    <AlertCircle className="h-4 w-4" />
                    <span>Habilidades Faltantes o No Explícitas en el CV</span>
                  </div>
                  <div className="flex flex-wrap gap-2">
                    {job.evaluation.missing_skills.map((skill, idx) => (
                      <span
                        key={idx}
                        className="px-2.5 py-1 rounded-lg text-xs font-medium bg-amber-950/40 text-amber-300 border border-amber-800/50"
                      >
                        {skill}
                      </span>
                    ))}
                  </div>
                </div>
              )}

              {/* Red flags */}
              {job.evaluation?.red_flags && job.evaluation.red_flags.length > 0 && (
                <div className="p-3.5 rounded-xl border border-rose-900/60 bg-rose-950/20 space-y-1.5">
                  <div className="text-xs font-bold text-rose-400 flex items-center gap-1.5">
                    <AlertTriangle className="h-4 w-4" />
                    <span>Posibles Desajustes o Requisitos Estrictos</span>
                  </div>
                  <ul className="list-disc list-inside text-xs text-rose-200/80 space-y-0.5">
                    {job.evaluation.red_flags.map((rf, idx) => (
                      <li key={idx}>{rf}</li>
                    ))}
                  </ul>
                </div>
              )}

            </div>
          )}

          {/* TAB 2: DESCRIPTION */}
          {activeTab === "description" && (
            <div className="space-y-4">
              <div className="text-xs text-slate-400 leading-relaxed font-sans whitespace-pre-line p-4 rounded-xl border border-slate-800 bg-slate-900/40">
                {job.description}
              </div>
            </div>
          )}

          {/* TAB 3: TAILOR CV */}
          {activeTab === "tailor" && (
            <div className="space-y-4">
              {!tailorResult && (
                <div className="p-6 rounded-xl border border-dashed border-slate-800 bg-slate-900/30 text-center space-y-3">
                  <Sparkles className="h-8 w-8 text-cyan-400 mx-auto" />
                  <h3 className="text-sm font-bold text-slate-200">
                    Adaptación Estratégica de CV
                  </h3>
                  <p className="text-xs text-slate-400 max-w-md mx-auto">
                    El agente comparará esta vacante con tu experiencia en <span className="text-slate-300">Robot.com</span>, el proyecto en <span className="text-slate-300">AROL / LangGraph</span>, tu trabajo en <span className="text-slate-300">ROS2 / Micro-ROS</span> y tus notas en Polito para recomendarte exactamente qué destacar.
                  </p>
                  <button
                    onClick={handleRunTailor}
                    disabled={isTailoring}
                    className="px-4 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs transition-all shadow-md shadow-cyan-500/20"
                  >
                    {isTailoring ? "Generando recomendaciones..." : "Generar Recomendaciones para mi CV"}
                  </button>
                </div>
              )}

              {tailorResult && (
                <div className="space-y-4">
                  <div className="flex items-center justify-between">
                    <span className="text-xs font-bold text-cyan-400 flex items-center gap-1.5">
                      <Sparkles className="h-4 w-4" />
                      Recomendaciones Personalizadas
                    </span>
                    <button
                      onClick={handleCopyTailor}
                      className="flex items-center gap-1.5 text-xs text-slate-300 hover:text-white bg-slate-800 border border-slate-700 px-3 py-1.5 rounded-lg transition-colors"
                    >
                      {copied ? <Check className="h-3.5 w-3.5 text-emerald-400" /> : <Copy className="h-3.5 w-3.5" />}
                      <span>{copied ? "Copiado" : "Copiar Texto"}</span>
                    </button>
                  </div>

                  <div className="p-5 rounded-xl border border-slate-800 bg-slate-900/60 text-xs text-slate-200 whitespace-pre-line leading-relaxed font-sans space-y-2">
                    {tailorResult}
                  </div>
                </div>
              )}
            </div>
          )}

        </div>

      </div>
    </div>
  );
};

