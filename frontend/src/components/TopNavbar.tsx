import React, { useState } from "react";
import {
  Bot,
  Sparkles,
  RefreshCw,
  Layers,
  MessageSquareText,
  TableProperties,
  Settings2,
  BellRing,
} from "lucide-react";
import { GeminiConfig, SchedulerConfig } from "../types";

export type AppView = "feed" | "chat" | "table" | "settings";

interface TopNavbarProps {
  currentView: AppView;
  onSelectView: (view: AppView) => void;
  geminiConfig: GeminiConfig | null;
  schedulerConfig: SchedulerConfig | null;
  onChangeGeminiModel: (modelName: string) => Promise<void>;
  onTriggerSweep: () => Promise<void>;
  isSweeping: boolean;
  totalJobs: number;
}

export const TopNavbar: React.FC<TopNavbarProps> = ({
  currentView,
  onSelectView,
  geminiConfig,
  schedulerConfig,
  onChangeGeminiModel,
  onTriggerSweep,
  isSweeping,
  totalJobs,
}) => {
  const [changingModel, setChangingModel] = useState(false);

  const handleModelChange = async (e: React.ChangeEvent<HTMLSelectElement>) => {
    setChangingModel(true);
    try {
      await onChangeGeminiModel(e.target.value);
    } finally {
      setChangingModel(false);
    }
  };

  const configured = Boolean(geminiConfig?.configured);
  const dailyActive = Boolean(schedulerConfig?.enabled);

  return (
    <header className="sticky top-0 z-40 w-full border-b border-slate-800/90 bg-[#090d16]/90 backdrop-blur-md">
      <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-3">
        {/* Brand + Navigation */}
        <div className="flex items-center gap-5">
          <button
            onClick={() => onSelectView("feed")}
            className="flex items-center gap-2.5 text-left group"
          >
            <div className="h-9 w-9 rounded-xl bg-gradient-to-tr from-sky-500 via-cyan-400 to-indigo-500 flex items-center justify-center shadow-lg shadow-cyan-500/20">
              <Bot className="h-5 w-5 text-slate-950" />
            </div>
            <div>
              <div className="font-extrabold text-sm sm:text-base tracking-tight text-white flex items-center gap-1.5">
                jsearch
                <span className="text-cyan-300 font-mono text-[11px] px-1.5 py-0.5 rounded bg-cyan-950/70 border border-cyan-800/70">
                  v2 · Gemini
                </span>
              </div>
              <div className="text-[11px] text-slate-400 font-medium">
                Robotics & Physical AI · Europe
              </div>
            </div>
          </button>

          <nav className="hidden md:flex items-center gap-1 bg-slate-900/80 p-1 rounded-xl border border-slate-800">
            <button
              onClick={() => onSelectView("feed")}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg transition-all ${
                currentView === "feed"
                  ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/30"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
              }`}
            >
              <Layers className="h-3.5 w-3.5" />
              Dashboard
            </button>
            <button
              onClick={() => onSelectView("chat")}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg transition-all ${
                currentView === "chat"
                  ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/30"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
              }`}
            >
              <MessageSquareText className="h-3.5 w-3.5" />
              Multi-Agente
            </button>
            <button
              onClick={() => onSelectView("table")}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg transition-all ${
                currentView === "table"
                  ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/30"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
              }`}
            >
              <TableProperties className="h-3.5 w-3.5" />
              Explorador
              {totalJobs > 0 && (
                <span className="ml-0.5 px-1.5 rounded-full bg-slate-800 text-[10px] text-slate-300 font-mono">
                  {totalJobs}
                </span>
              )}
            </button>
            <button
              onClick={() => onSelectView("settings")}
              className={`flex items-center gap-1.5 px-3 py-1.5 text-xs font-semibold rounded-lg transition-all ${
                currentView === "settings"
                  ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/30"
                  : "text-slate-400 hover:text-slate-200 hover:bg-slate-800/50"
              }`}
            >
              <Settings2 className="h-3.5 w-3.5" />
              Gemini & Alertas
              {dailyActive && (
                <span className="h-1.5 w-1.5 rounded-full bg-emerald-400 animate-pulse" title="Reporte diario activo" />
              )}
            </button>
          </nav>
        </div>

        {/* Right Controls: Google Gemini Model Selector + Sweep Button */}
        <div className="flex items-center gap-2.5">
          {/* Google Gemini Only Selector */}
          <div className="flex items-center gap-2 bg-slate-900/90 border border-slate-800 rounded-xl px-2.5 py-1.5">
            <button
              onClick={() => onSelectView("settings")}
              title={configured ? "Google Gemini conectado" : "Configura tu GEMINI_API_KEY"}
              className="flex items-center gap-1.5 text-xs font-semibold"
            >
              <Sparkles className="h-3.5 w-3.5 text-sky-400" />
              <span className="hidden lg:inline text-slate-200">Gemini</span>
              <span
                className={`h-2 w-2 rounded-full ${
                  configured ? "bg-emerald-400 shadow-sm shadow-emerald-400/50" : "bg-amber-400 animate-pulse"
                }`}
              />
            </button>

            <select
              value={geminiConfig?.active_model || "gemini-3.1-flash-lite"}
              onChange={handleModelChange}
              disabled={changingModel}
              aria-label="Seleccionar modelo Google Gemini"
              className="bg-slate-950 border border-slate-800 text-[11px] font-mono text-sky-300 rounded-lg px-2 py-1 focus:outline-none focus:border-cyan-500 cursor-pointer max-w-[165px]"
            >
              {(geminiConfig?.available_models?.length
                ? geminiConfig.available_models
                : ["gemini-3.1-flash-lite", "gemini-3.5-flash-lite", "gemini-3.5-flash", "gemini-3.1-pro-preview"]
              ).map((m) => (
                <option key={m} value={m}>
                  {m}
                </option>
              ))}
            </select>
          </div>

          {dailyActive && (
            <button
              onClick={() => onSelectView("settings")}
              title={`Reporte diario programado a las ${schedulerConfig?.time} (${schedulerConfig?.timezone})`}
              className="hidden xl:flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl bg-emerald-950/60 border border-emerald-800/60 text-emerald-300 text-[11px] font-mono"
            >
              <BellRing className="h-3.5 w-3.5" />
              {schedulerConfig?.time}
            </button>
          )}

          {/* Trigger Sweep Button */}
          <button
            onClick={onTriggerSweep}
            disabled={isSweeping}
            className={`flex items-center gap-2 px-3.5 py-2 text-xs font-bold rounded-xl transition-all ${
              isSweeping
                ? "bg-slate-800 text-slate-400 cursor-not-allowed border border-slate-700"
                : "bg-gradient-to-r from-cyan-400 to-sky-500 hover:from-cyan-300 hover:to-sky-400 text-slate-950 shadow-md shadow-cyan-500/20"
            }`}
          >
            <RefreshCw className={`h-3.5 w-3.5 ${isSweeping ? "animate-spin text-cyan-400" : ""}`} />
            <span className="hidden sm:inline">{isSweeping ? "Buscando..." : "Barrido Europa"}</span>
          </button>
        </div>
      </div>

      {/* Mobile Navigation */}
      <div className="flex md:hidden items-center justify-around border-t border-slate-800/80 py-2 px-2 bg-slate-950/80 text-[11px]">
        {(
          [
            ["feed", "Dashboard", Layers],
            ["chat", "Chat", MessageSquareText],
            ["table", "Tabla", TableProperties],
            ["settings", "Alertas", Settings2],
          ] as const
        ).map(([id, label, Icon]) => (
          <button
            key={id}
            onClick={() => onSelectView(id)}
            className={`flex items-center gap-1 px-2.5 py-1 rounded-lg ${
              currentView === id ? "bg-cyan-500/20 text-cyan-300 font-semibold" : "text-slate-400"
            }`}
          >
            <Icon className="h-3.5 w-3.5" />
            {label}
          </button>
        ))}
      </div>
    </header>
  );
};
