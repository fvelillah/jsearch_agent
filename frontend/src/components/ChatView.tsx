import React, { useState, useRef, useEffect } from "react";
import { 
  Send, 
  Bot, 
  User, 
  Wrench, 
  CheckCircle, 
  Sparkles, 
  PlusCircle, 
  ExternalLink, 
  X, 
  Globe, 
  Search, 
  FileText, 
  Database 
} from "lucide-react";
import { ChatMessage, Job } from "../types";
import { streamChat } from "../api/client";

interface ChatViewProps {
  activeJob: Job | null;
  onClearActiveJob: () => void;
  onJobAddedToTable: () => void;
}

export const ChatView: React.FC<ChatViewProps> = ({
  activeJob,
  onClearActiveJob,
  onJobAddedToTable,
}) => {
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: "welcome",
      role: "assistant",
      content: `Hola Fernando. Soy tu agente de búsqueda e inteligencia laboral en **Robótica, Physical AI y Sistemas Ciberfísicos**.\n\nPuedo investigar portales ATS (Greenhouse, Lever, Ashby), analizar URLs de ofertas, consultar tus 290+ posiciones guardadas o recomendarte cómo adaptar tu CV basándome en tus proyectos en Polito y EIA. ¿Por dónde empezamos hoy?`,
      timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
    },
  ]);

  const [input, setInput] = useState("");
  const [isStreaming, setIsStreaming] = useState(false);
  const [activeTool, setActiveTool] = useState<{ tool: string; input?: string } | null>(null);
  const messagesEndRef = useRef<HTMLDivElement>(null);

  const scrollToBottom = () => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  useEffect(() => {
    scrollToBottom();
  }, [messages, activeTool]);

  // When activeJob changes from Feed, inject a notification
  useEffect(() => {
    if (activeJob) {
      setMessages((prev) => [
        ...prev,
        {
          id: `context-${Date.now()}`,
          role: "system",
          content: `Contexto cargado: **${activeJob.title}** en **${activeJob.company}** (Score: ${activeJob.evaluation?.match_score || 'N/A'}/100). Puedes pedirme adaptar tu CV para esta vacante o analizar sus requisitos a fondo.`,
          timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
        },
      ]);
    }
  }, [activeJob?.id]);

  const quickPrompts = [
    {
      label: "Investigar Figure AI",
      prompt: "Investiga Figure AI: tecnología desarrollada, stack tecnológico y vacantes abiertas.",
      icon: Globe,
    },
    {
      label: "¿Startups en Europa con C++ y ROS2?",
      prompt: "¿Cuáles startups o empresas en Europa piden C++ y ROS2 en nuestra base de datos local?",
      icon: Database,
    },
    {
      label: "Adaptar CV para vacante activa",
      prompt: activeJob
        ? `¿Cómo puedo adaptar mi CV (data/cv.md) para la vacante de ${activeJob.title} en ${activeJob.company}?`
        : "¿Cuáles son los 3 proyectos más fuertes de mi CV para puestos de Physical AI?",
      icon: FileText,
    },
    {
      label: "Buscar roles de Physical AI",
      prompt: "Busca nuevas oportunidades de 'Physical AI' y 'Autonomous Mobile Robots' en Europa.",
      icon: Search,
    },
  ];

  const handleSend = async (textToSend?: string) => {
    const text = textToSend || input;
    if (!text.trim() || isStreaming) return;

    const userMessageId = `user-${Date.now()}`;
    const assistantMessageId = `agent-${Date.now()}`;

    setMessages((prev) => [
      ...prev,
      {
        id: userMessageId,
        role: "user",
        content: text,
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      },
    ]);

    setInput("");
    setIsStreaming(true);
    setActiveTool(null);

    // Placeholder for assistant
    setMessages((prev) => [
      ...prev,
      {
        id: assistantMessageId,
        role: "assistant",
        content: "",
        timestamp: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }),
      },
    ]);

    let accumulatedContent = "";

    streamChat(
      text,
      activeJob ? activeJob.id : null,
      (event) => {
        if (event.type === "tool_start") {
          setActiveTool({ tool: event.tool, input: event.input });
        } else if (event.type === "tool_end") {
          setActiveTool(null);
        } else if (event.type === "content_chunk") {
          accumulatedContent += event.chunk;
          setMessages((prev) =>
            prev.map((msg) =>
              msg.id === assistantMessageId
                ? { ...msg, content: accumulatedContent }
                : msg
            )
          );
        } else if (event.type === "done") {
          setActiveTool(null);
          setIsStreaming(false);
        }
      },
      (error) => {
        console.error("Chat error:", error);
        setIsStreaming(false);
        setActiveTool(null);
      },
      () => {
        setIsStreaming(false);
        setActiveTool(null);
      }
    );
  };

  const getToolDisplayName = (toolName: string) => {
    switch (toolName) {
      case "research_company":
        return "Investigando empresa y portal de carreras";
      case "search_custom_jobs":
        return "Buscando vacantes en tableros ATS y portales de empleo";
      case "analyze_specific_job_url":
        return "Extrayendo URL y evaluando afinidad contra cv.md";
      case "tailor_cv_for_job":
        return "Calculando sugerencias de adaptación de CV";
      case "query_local_database":
        return "Consultando base de datos SQLite y vectores en Qdrant";
      default:
        return `Ejecutando herramienta: ${toolName}`;
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-6 h-[calc(100vh-4rem)] flex flex-col gap-4">
      
      {/* Active Job Context Notification Bar */}
      {activeJob && (
        <div className="flex items-center justify-between bg-cyan-950/40 border border-cyan-800/60 rounded-xl px-4 py-2 text-xs">
          <div className="flex items-center gap-2 text-cyan-200">
            <span className="font-semibold">Contexto cargado:</span>
            <span className="font-bold text-white">{activeJob.title}</span>
            <span className="text-slate-400">en {activeJob.company}</span>
            <span className="px-1.5 py-0.2 rounded bg-cyan-900 font-mono text-[11px] text-cyan-300">
              Score: {activeJob.evaluation?.match_score || "N/A"}%
            </span>
          </div>
          <button
            onClick={onClearActiveJob}
            className="text-slate-400 hover:text-white p-1 rounded-md"
            title="Desactivar contexto de esta vacante"
          >
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      {/* Main Container: Chat + Quick Prompts */}
      <div className="flex-1 flex gap-6 min-h-0">
        
        {/* Chat Stream Window */}
        <div className="flex-1 flex flex-col rounded-2xl border border-slate-800 bg-slate-900/40 backdrop-blur-md overflow-hidden">
          
          {/* Messages list */}
          <div className="flex-1 overflow-y-auto p-4 sm:p-6 space-y-5">
            {messages.map((m) => {
              const isUser = m.role === "user";
              const isSys = m.role === "system";

              if (isSys) {
                return (
                  <div key={m.id} className="flex justify-center">
                    <div className="bg-slate-800/70 border border-slate-700/60 text-slate-300 text-xs px-3.5 py-1.5 rounded-full">
                      {m.content}
                    </div>
                  </div>
                );
              }

              return (
                <div
                  key={m.id}
                  className={`flex items-start gap-3 ${isUser ? "flex-row-reverse" : "flex-row"}`}
                >
                  {/* Avatar */}
                  <div
                    className={`h-8 w-8 rounded-lg flex items-center justify-center shrink-0 text-xs font-bold ${
                      isUser
                        ? "bg-slate-800 text-slate-200 border border-slate-700"
                        : "bg-cyan-500/20 text-cyan-400 border border-cyan-500/40"
                    }`}
                  >
                    {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
                  </div>

                  {/* Message Bubble */}
                  <div className={`max-w-[85%] sm:max-w-[75%] space-y-1.5`}>
                    <div
                      className={`p-4 rounded-2xl text-xs sm:text-sm leading-relaxed ${
                        isUser
                          ? "bg-cyan-600 text-white rounded-tr-none font-medium"
                          : "bg-slate-900 border border-slate-800 text-slate-200 rounded-tl-none whitespace-pre-line"
                      }`}
                    >
                      {m.content || (isStreaming ? "Pensando..." : "")}
                    </div>
                    <div
                      className={`text-[10px] text-slate-500 font-mono px-1 ${
                        isUser ? "text-right" : "text-left"
                      }`}
                    >
                      {m.timestamp}
                    </div>
                  </div>
                </div>
              );
            })}

            {/* Real-time Tool Execution Indicator */}
            {activeTool && (
              <div className="flex items-center gap-3 p-3 rounded-xl bg-cyan-950/40 border border-cyan-800/80 text-xs text-cyan-200 animate-pulse">
                <Wrench className="h-4 w-4 text-cyan-400 animate-spin" />
                <div className="space-y-0.5">
                  <div className="font-bold flex items-center gap-2">
                    <span>{getToolDisplayName(activeTool.tool)}</span>
                    <span className="font-mono text-[10px] px-1.5 py-0.2 rounded bg-cyan-900/80 text-cyan-300">
                      {activeTool.tool}
                    </span>
                  </div>
                  {activeTool.input && (
                    <div className="font-mono text-[11px] text-slate-400 truncate max-w-lg">
                      Parámetros: {activeTool.input}
                    </div>
                  )}
                </div>
              </div>
            )}

            <div ref={messagesEndRef} />
          </div>

          {/* Input Box */}
          <div className="p-4 border-t border-slate-800 bg-slate-950/80">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSend();
              }}
              className="flex items-center gap-2"
            >
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Escribe una instrucción (ej. 'Investiga 1X', 'Busca roles de AMR en Turín', 'Analiza esta URL: https://...')"
                disabled={isStreaming}
                className="flex-1 bg-slate-900 border border-slate-800 text-xs sm:text-sm text-slate-100 rounded-xl px-4 py-3 focus:outline-none focus:border-cyan-500 transition-colors"
              />
              <button
                type="submit"
                disabled={isStreaming || !input.trim()}
                className={`p-3 rounded-xl font-bold transition-all ${
                  isStreaming || !input.trim()
                    ? "bg-slate-800 text-slate-600 cursor-not-allowed"
                    : "bg-cyan-500 hover:bg-cyan-400 text-slate-950 shadow-md shadow-cyan-500/20"
                }`}
              >
                <Send className="h-4 w-4" />
              </button>
            </form>
          </div>

        </div>

        {/* Sidebar: Quick Prompts & Insights */}
        <div className="hidden lg:flex w-80 flex-col gap-4">
          <div className="p-4 rounded-2xl border border-slate-800 bg-slate-900/50 space-y-3">
            <div className="flex items-center gap-2 text-xs font-bold text-slate-300">
              <Sparkles className="h-4 w-4 text-cyan-400" />
              <span>Prompts Rápidos</span>
            </div>
            <div className="space-y-2">
              {quickPrompts.map((item, idx) => {
                const IconComponent = item.icon;
                return (
                  <button
                    key={idx}
                    onClick={() => handleSend(item.prompt)}
                    disabled={isStreaming}
                    className="w-full text-left p-2.5 rounded-xl bg-slate-950/60 border border-slate-800/80 hover:border-cyan-500/50 hover:bg-slate-900 text-xs transition-all group"
                  >
                    <div className="flex items-center gap-2 text-cyan-400 font-semibold mb-0.5">
                      <IconComponent className="h-3.5 w-3.5" />
                      <span>{item.label}</span>
                    </div>
                    <div className="text-[11px] text-slate-400 line-clamp-2">
                      {item.prompt}
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          <div className="p-4 rounded-2xl border border-slate-800 bg-slate-900/30 text-xs space-y-2 text-slate-400">
            <div className="font-bold text-slate-300 flex items-center gap-1.5">
              <span>Consejo de Búsqueda</span>
            </div>
            <p className="text-[11px] leading-relaxed">
              Puedes pegar directamente la URL de cualquier oferta de LinkedIn, Greenhouse o Ashby en el chat. El agente extraerá los requisitos y generará un score estructurado.
            </p>
          </div>
        </div>

      </div>

    </div>
  );
};

