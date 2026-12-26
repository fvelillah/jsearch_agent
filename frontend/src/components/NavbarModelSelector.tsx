import React, { useState } from "react";
import { Bot, Cpu, Sparkles, RefreshCw, Layers, MessageSquareText, TableProperties, CheckCircle2 } from "lucide-react";
import { ModelConfig } from "../types";

interface NavbarProps {
  currentView: "feed" | "chat" | "table";
  onSelectView: (view: "feed" | "chat" | "table") => void;
  modelConfig: ModelConfig | null;
  onUpdateModel: (provider: "local" | "api" | "hybrid", modelName?: string) => Promise<void>;
  onTriggerSweep: () => Promise<void>;
  isSweeping: boolean;
  totalJobs: number;
}

export const NavbarModelSelector: React.FC<NavbarProps> = ({
  currentView,
  onSelectView,
  modelConfig,
  onUpdateModel,
  onTriggerSweep,
  isSweeping,
  totalJobs,
}) => {
  const [isChanging, setIsChanging] = useState(false);

  const handleProviderChange = async (provider: "local" | "api" | "hybrid") => {
    setIsChanging(true);
    try {
      await onUpdateModel(provider);
    } finally {
      setIsChanging(false);
    }
  };

  const handleModelChange = async (e: React.ChangeEvent<HTMLSelectElement>) => {
    if (!modelConfig) return;
    setIsChanging(true);
    try {
      await onUpdateModel(modelConfig.active_provider, e.target.value);
    } finally {
      setIsChanging(false);
    }
  };

  const activeProvider = modelConfig?.active_provider || "hybrid";
  const ollamaOnline = modelConfig?.ollama_online || false;

  return (
    <header className="sticky top-0 z-40 w-full border-b border-slate-800 bg-[#090d16]/90 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        
        {/* Brand & Stats */}
        <div className="flex items-center gap-6">
          <div className="flex items-center gap-2.5 cursor-pointer" onClick={() => onSelectView("feed")}>
            <div className="h-9 w-9 rounded-lg bg-gradient-to-tr from-cyan-600 via-sky-500 to-indigo-500 flex items-center justify-center shadow-lg shadow-cyan-500/20">
              <Bot className="h-5 w-5 text-white" />
            </div>
            <div>
              <span className="font-extrabold text-base tracking-tight text-white flex items-center gap-1.5">
                jsearch <span className="text-cyan-400 font-mono text-sm px-1.5 py-0.5 rounded bg-cyan-950/60 border border-cyan-800/60">agent</span>
              </span>
              <div className="text-[11px] text-slate-400 font-medium">Physical AI & Robotics</div>
            </div>
          </div>

          {/* Navigation Tabs */}
          <nav className="hidden md:flex items-center gap-1 bg-slate-900/80 p-1 rounded-lg border border-slate-800">
            <button
              onClick={() => onSelectView("feed")}
              className={`flex items-center gap-2 px-3.5 py-1.5 text-xs font-semibold rounded-md transition-all ${
                currentView === "feed"
                  ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 shadow-sm"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
              }`}
            >
              <Layers className="h-3.5 w-3.5" />
              Feed Destacado
            </button>
            <button
              onClick={() => onSelectView("chat")}
              className={`flex items-center gap-2 px-3.5 py-1.5 text-xs font-semibold rounded-md transition-all ${
                currentView === "chat"
                  ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 shadow-sm"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
              }`}
            >
              <MessageSquareText className="h-3.5 w-3.5" />
              Chat Agéntico
            </button>
            <button
              onClick={() => onSelectView("table")}
              className={`flex items-center gap-2 px-3.5 py-1.5 text-xs font-semibold rounded-md transition-all ${
                currentView === "table"
                  ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/30 shadow-sm"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
              }`}
            >
              <TableProperties className="h-3.5 w-3.5" />
              Tabla & Filtros
              {totalJobs > 0 && (
                <span className="ml-1 px-1.5 py-0.2 rounded-full bg-slate-800 text-[10px] text-slate-300 font-mono">
                  {totalJobs}
                </span>
              )}
            </button>
          </nav>
        </div>

        {/* Right Section: Live Model Selector & Trigger Sweep */}
        <div className="flex items-center gap-3">
          
          {/* Live Dual Model Selector */}
          <div className="flex items-center bg-slate-900/90 border border-slate-800 rounded-lg p-1">
            {/* Mode Selector Pill Buttons */}
            <div className="flex items-center">
              <button
                onClick={() => handleProviderChange("local")}
                disabled={isChanging}
                title="Modo Local Costo $0 con Ollama"
                className={`flex items-center gap-1.5 px-2.5 py-1 text-xs rounded transition-all ${
                  activeProvider === "local"
                    ? "bg-emerald-500/20 text-emerald-300 font-semibold border border-emerald-500/40"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <Cpu className="h-3 w-3" />
                <span className="hidden sm:inline">Local</span>
                <span className={`h-1.5 w-1.5 rounded-full ${ollamaOnline ? "bg-emerald-400 animate-pulse" : "bg-amber-400"}`} />
              </button>

              <button
                onClick={() => handleProviderChange("hybrid")}
                disabled={isChanging}
                title="Modo Híbrido: Local para scoring masivo + API para razonamiento complejo"
                className={`flex items-center gap-1.5 px-2.5 py-1 text-xs rounded transition-all ${
                  activeProvider === "hybrid"
                    ? "bg-cyan-500/20 text-cyan-300 font-semibold border border-cyan-500/40"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <Sparkles className="h-3 w-3" />
                <span className="hidden sm:inline">Híbrido</span>
              </button>

              <button
                onClick={() => handleProviderChange("api")}
                disabled={isChanging}
                title="Modo Low-Cost API (Gemini / DeepSeek / GPT-4o-mini)"
                className={`flex items-center gap-1.5 px-2.5 py-1 text-xs rounded transition-all ${
                  activeProvider === "api"
                    ? "bg-indigo-500/20 text-indigo-300 font-semibold border border-indigo-500/40"
                    : "text-slate-400 hover:text-slate-200"
                }`}
              >
                <Bot className="h-3 w-3" />
                <span className="hidden sm:inline">API</span>
              </button>
            </div>

            {/* Model Name Dropdown */}
            <select
              value={modelConfig?.active_model_name || "qwen2.5:3b"}
              onChange={handleModelChange}
              disabled={isChanging}
              className="ml-1.5 bg-slate-950 border border-slate-800 text-[11px] font-mono text-slate-300 rounded px-2 py-1 focus:outline-none focus:border-cyan-500 cursor-pointer"
            >
              {modelConfig?.ollama_models?.map((m) => (
                <option key={`ollama-${m}`} value={m}>
                  ollama/{m}
                </option>
              ))}
              <option value="gemini-3.5-flash">gemini-3.5-flash</option>
              <option value="deepseek-chat">deepseek-chat</option>
              <option value="gpt-4o-mini">gpt-4o-mini</option>
            </select>
          </div>

          {/* Trigger Sweep Button */}
          <button
            onClick={onTriggerSweep}
            disabled={isSweeping}
            className={`flex items-center gap-2 px-3.5 py-1.5 text-xs font-semibold rounded-lg shadow-sm transition-all ${
              isSweeping
                ? "bg-slate-800 text-slate-400 cursor-not-allowed border border-slate-700"
                : "bg-gradient-to-r from-cyan-500 to-blue-600 hover:from-cyan-400 hover:to-blue-500 text-slate-950 font-bold hover:shadow-cyan-500/20 shadow-md"
            }`}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isSweeping ? "animate-spin text-cyan-400" : ""}`} />
            <span>{isSweeping ? "Barriendo ATS..." : "Ejecutar Barrido"}</span>
          </button>
        </div>

      </div>
    </header>
  );
};
