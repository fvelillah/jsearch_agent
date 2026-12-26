import React, { useEffect, useRef, useState } from "react";
import {
  Send,
  Bot,
  User,
  Wrench,
  Sparkles,
  X,
  Globe,
  Search,
  FileText,
  Database,
  BellRing,
} from "lucide-react";
import { ChatMessage, Job } from "../types";
import { streamAgentChat } from "../api/client";

interface AgentChatViewProps {
  activeJob: Job | null;
  onClearActiveJob: () => void;
  onJobsUpdated: () => Promise<void>;
}

export const AgentChatView: React.FC<AgentChatViewProps> = ({
  activeJob,
  onClearActiveJob,
  onJobsUpdated,
}) => {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome-v2",
      role: "assistant",
      content:
        "Hola Fernando. Soy el coordinador multi-agente de **jsearch agent v2** (100% Google Gemini).\n\n" +
        "Puedo buscar en vivo en internet ofertas e internships de **Robótica y Physical AI en Europa**, consultar tu base de datos local, investigar empresas como **Wayve, ANYbotics, 1X o Helsing**, adaptar tu CV o enviar tu reporte diario a **Telegram / WhatsApp**. ¿Qué investigamos hoy?",
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    },
  ]);

  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [activeAgentTrace, setActiveAgentTrace] = useState<{ agent: string; tool?: string; input?: string } | null>(null);
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, activeAgentTrace]);

  useEffect(() => {
    if (activeJob) {
      setMessages((prev) => [
        ...prev,
        {
          id: `ctx-${Date.now()}`,
          role: "system",
          content: `Contexto activo: ${activeJob.title} en ${activeJob.company} (${activeJob.location} · Score ${activeJob.evaluation?.match_score ?? "N/A"}/100).`,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    }
  }, [activeJob?.id]);

  const quickPrompts = [
    {
      label: "Internships Europa (Internet + DB)",
      prompt: "Investiga ofertas en Europa de Internships basados en mi CV en empresas top en robótica y Physical AI.",
      icon: Search,
    },
    {
      label: "Startups EU con ROS2 y C++",
      prompt: "¿Qué vacantes en Europa de nuestra base de datos piden ROS2 y C++?",
      icon: Database,
    },
    {
      label: "Investigar ANYbotics y Wayve",
      prompt: "Investiga ANYbotics en Zúrich y Wayve en Londres: qué tecnologías desarrollan y qué vacantes tienen abiertas.",
      icon: Globe,
    },
    {
      label: "Adaptar CV a vacante activa",
      prompt: activeJob
        ? `Genera recomendaciones detalladas para adaptar mi CV a la vacante ID ${activeJob.id} (${activeJob.title} en ${activeJob.company}).`
        : "Busca la mejor vacante de Europa en mi Dashboard y dime cómo adaptar mi CV para ella.",
      icon: FileText,
    },
    {
      label: "Enviar reporte diario ahora",
      prompt: "Genera el reporte diario con las mejores oportunidades en Europa y envíalo a mis canales conectados (Telegram/WhatsApp).",
      icon: BellRing,
    },
  ];

  const handleSend = (preset?: string) => {
    const text = (preset ?? input).trim();
    if (!text || isStreaming) return;

    const userId = `u-${Date.now()}`;
    const assistantId = `a-${Date.now()}`;
    const ts = new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });

    setMessages((prev) => [
      ...prev,
      { id: userId, role: "user", content: text, timestamp: ts },
      { id: assistantId, role: "assistant", content: "", timestamp: ts },
    ]);
    setInput("");
    setIsStreaming(true);
    setActiveAgentTrace({ agent: "Coordinador Gemini analizando solicitud..." });

    let acc = "";
    let modifiedJobs = false;

    streamAgentChat(
      text,
      activeJob ? activeJob.id : null,
      (ev) => {
        if (ev.type === "agent_status") {
          setActiveAgentTrace({ agent: ev.agent });
        } else if (ev.type === "tool_start") {
          if (["web_search_europe_jobs", "analyze_job_url"].includes(ev.tool)) {
            modifiedJobs = true;
          }
          setActiveAgentTrace({ agent: ev.agent || ev.tool, tool: ev.tool, input: ev.input });
        } else if (ev.type === "tool_end") {
          setActiveAgentTrace({ agent: "Coordinador Gemini sintetizando resultados..." });
        } else if (ev.type === "content_chunk") {
          acc += ev.chunk;
          setMessages((prev) =>
            prev.map((m) => (m.id === assistantId ? { ...m, content: acc } : m))
          );
        } else if (ev.type === "done") {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === assistantId ? { ...m, content: acc || ev.full_content || "", modelUsed: ev.model_used } : m
            )
          );
          setActiveAgentTrace(null);
          setIsStreaming(false);
          if (modifiedJobs) {
            onJobsUpdated();
          }
        }
      },
      () => {
        setActiveAgentTrace(null);
        setIsStreaming(false);
      },
      () => {
        setActiveAgentTrace(null);
        setIsStreaming(false);
      }
    );
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 h-[calc(100vh-4.5rem)] flex flex-col gap-4">
      {activeJob && (
        <div className="flex items-center justify-between bg-cyan-950/40 border border-cyan-800/60 rounded-xl px-4 py-2 text-xs">
          <div className="flex flex-wrap items-center gap-2 text-cyan-200">
            <span className="font-semibold">Vacante en contexto:</span>
            <span className="font-bold text-white">{activeJob.title}</span>
            <span className="text-slate-400">en {activeJob.company}</span>
            <span className="px-1.5 py-0.5 rounded bg-cyan-900 font-mono text-[11px] text-cyan-300">
              Score: {activeJob.evaluation?.match_score ?? "N/A"}%
            </span>
          </div>
          <button onClick={onClearActiveJob} className="text-slate-400 hover:text-white p-1">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <div className="flex-1 flex gap-6 min-h-0">
        {/* Main Chat Area */}
        <div className="flex-1 flex flex-col rounded-2xl border border-slate-800 bg-slate-900/40 overflow-hidden">
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
            {messages.map((m) => {
              if (m.role === "system") {
                return (
                  <div key={m.id} className="flex justify-center">
                    <div className="bg-slate-800/70 border border-slate-700/60 text-slate-300 text-xs px-3.5 py-1.5 rounded-full">
                      {m.content}
                    </div>
                  </div>
                );
              }
              const isUser = m.role === "user";
              return (
                <div key={m.id} className={`flex items-start gap-3 ${isUser ? "flex-row-reverse" : "flex-row"}`}>
                  <div
                    className={`h-8 w-8 rounded-xl flex items-center justify-center shrink-0 ${
                      isUser
                        ? "bg-slate-800 text-slate-200 border border-slate-700"
                        : "bg-sky-500/15 text-sky-400 border border-sky-500/30"
                    }`}
                  >
                    {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
                  </div>
                  <div className="max-w-[85%] sm:max-w-[78%] space-y-1">
                    <div
                      className={`p-4 rounded-2xl text-xs sm:text-sm leading-relaxed whitespace-pre-wrap break-words ${
                        isUser
                          ? "bg-cyan-600 text-white rounded-tr-none font-medium"
                          : "bg-slate-900 border border-slate-800 text-slate-200 rounded-tl-none"
                      }`}
                    >
                      {m.content || (isStreaming ? "Ejecutando agentes..." : "")}
                    </div>
                    <div className={`text-[10px] text-slate-500 font-mono px-1 ${isUser ? "text-right" : "text-left"}`}>
                      {m.timestamp}
                      {m.modelUsed && <span className="ml-2 text-sky-400/80">· {m.modelUsed}</span>}
                    </div>
                  </div>
                </div>
              );
            })}

            {activeAgentTrace && (
              <div className="flex items-center gap-3 p-3.5 rounded-xl bg-sky-950/40 border border-sky-800/70 text-xs text-sky-200">
                <Wrench className="h-4 w-4 text-sky-400 animate-spin shrink-0" />
                <div className="min-w-0">
                  <div className="font-bold flex items-center gap-2 flex-wrap">
                    <span>{activeAgentTrace.agent}</span>
                    {activeAgentTrace.tool && (
                      <span className="font-mono text-[10px] px-1.5 py-0.5 rounded bg-sky-900/80 text-sky-300">
                        {activeAgentTrace.tool}
                      </span>
                    )}
                  </div>
                  {activeAgentTrace.input && (
                    <div className="font-mono text-[11px] text-slate-400 truncate max-w-xl mt-0.5">
                      {activeAgentTrace.input}
                    </div>
                  )}
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>

          {/* Input */}
          <form
            onSubmit={(e) => {
              e.preventDefault();
              handleSend();
            }}
            className="p-4 border-t border-slate-800 bg-slate-950/80 flex items-center gap-2"
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              disabled={isStreaming}
              placeholder="Ej: 'Busca internships en robótica en Alemania o Suiza', 'Analiza https://...', 'Envía el reporte a Telegram'"
              className="flex-1 bg-slate-900 border border-slate-800 text-xs sm:text-sm text-slate-100 rounded-xl px-4 py-3 focus:outline-none focus:border-cyan-500"
            />
            <button
              type="submit"
              disabled={isStreaming || !input.trim()}
              className="p-3 rounded-xl bg-cyan-500 hover:bg-cyan-400 disabled:bg-slate-800 disabled:text-slate-600 text-slate-950 font-bold transition-all"
            >
              <Send className="h-4 w-4" />
            </button>
          </form>
        </div>

        {/* Quick Prompts Sidebar */}
        <aside className="hidden lg:flex w-80 flex-col gap-4">
          <div className="p-4 rounded-2xl border border-slate-800 bg-slate-900/50 space-y-3">
            <div className="flex items-center gap-2 text-xs font-bold text-slate-200">
              <Sparkles className="h-4 w-4 text-cyan-400" />
              <span>Acciones Multi-Agente</span>
            </div>
            <div className="space-y-2">
              {quickPrompts.map((item, idx) => {
                const Icon = item.icon;
                return (
                  <button
                    key={idx}
                    onClick={() => handleSend(item.prompt)}
                    disabled={isStreaming}
                    className="w-full text-left p-3 rounded-xl bg-slate-950/70 border border-slate-800/80 hover:border-cyan-500/50 hover:bg-slate-900 text-xs transition-all"
                  >
                    <div className="flex items-center gap-2 text-cyan-400 font-semibold mb-0.5">
                      <Icon className="h-3.5 w-3.5" />
                      <span>{item.label}</span>
                    </div>
                    <div className="text-[11px] text-slate-400 line-clamp-2">{item.prompt}</div>
                  </button>
                );
              })}
            </div>
          </div>
        </aside>
      </div>
    </div>
  );
};
