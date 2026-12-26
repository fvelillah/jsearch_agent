import React, { useEffect, useState } from "react";
import {
  Sparkles,
  KeyRound,
  Send,
  BellRing,
  CheckCircle2,
  AlertCircle,
  Loader2,
  Clock,
  MessageCircle,
  Radio,
  Eye,
  RefreshCw,
} from "lucide-react";
import { GeminiConfig, MessagingConfig, ReportLogItem, SchedulerConfig } from "../types";
import {
  detectTelegramChatId,
  fetchReportHistory,
  fetchReportPreview,
  sendReportNow,
  testGeminiConnection,
  testMessagingChannel,
  updateGeminiConfig,
  updateMessagingConfig,
  updateSchedulerConfig,
} from "../api/client";

interface SettingsReportsViewProps {
  geminiConfig: GeminiConfig | null;
  messagingConfig: MessagingConfig | null;
  schedulerConfig: SchedulerConfig | null;
  onRefreshConfigs: () => Promise<void>;
  onNotify: (msg: string) => void;
}

export const SettingsReportsView: React.FC<SettingsReportsViewProps> = ({
  geminiConfig,
  messagingConfig,
  schedulerConfig,
  onRefreshConfigs,
  onNotify,
}) => {
  // --- Gemini state ---
  const [authMode, setAuthMode] = useState<"api_key" | "vertex_adc">(geminiConfig?.auth_mode || "api_key");
  const [apiKeyInput, setApiKeyInput] = useState("");
  const [selectedModel, setSelectedModel] = useState(geminiConfig?.active_model || "gemini-3.1-flash-lite");
  const [useGrounding, setUseGrounding] = useState(Boolean(geminiConfig?.use_search_grounding));
  const [cloudProject, setCloudProject] = useState(geminiConfig?.cloud_project || "");
  const [cloudLocation, setCloudLocation] = useState(geminiConfig?.cloud_location || "europe-west1");
  const [geminiTestRes, setGeminiTestRes] = useState<{ ok: boolean; text: string } | null>(null);
  const [testingGemini, setTestingGemini] = useState(false);

  // --- Telegram state ---
  const [tgEnabled, setTgEnabled] = useState(Boolean(messagingConfig?.telegram.enabled));
  const [tgToken, setTgToken] = useState("");
  const [tgChatId, setTgChatId] = useState(messagingConfig?.telegram.chat_id || "");
  const [detectingTg, setDetectingTg] = useState(false);
  const [testingTg, setTestingTg] = useState(false);

  // --- WhatsApp state ---
  const [waEnabled, setWaEnabled] = useState(Boolean(messagingConfig?.whatsapp.enabled));
  const [waProvider, setWaProvider] = useState<"callmebot" | "twilio" | "meta">(
    messagingConfig?.whatsapp.provider || "callmebot"
  );
  const [waCmbPhone, setWaCmbPhone] = useState(messagingConfig?.whatsapp.callmebot_phone || "");
  const [waCmbKey, setWaCmbKey] = useState("");
  const [waTwilioSid, setWaTwilioSid] = useState("");
  const [waTwilioToken, setWaTwilioToken] = useState("");
  const [waTwilioFrom, setWaTwilioFrom] = useState(messagingConfig?.whatsapp.twilio_from || "whatsapp:+14155238886");
  const [waTwilioTo, setWaTwilioTo] = useState(messagingConfig?.whatsapp.twilio_to || "");
  const [waMetaPhoneId, setWaMetaPhoneId] = useState(messagingConfig?.whatsapp.meta_phone_id || "");
  const [waMetaToken, setWaMetaToken] = useState("");
  const [waMetaTo, setWaMetaTo] = useState(messagingConfig?.whatsapp.meta_to || "");
  const [testingWa, setTestingWa] = useState(false);

  // --- Scheduler & Reports state ---
  const [schedEnabled, setSchedEnabled] = useState(Boolean(schedulerConfig?.enabled));
  const [schedTime, setSchedTime] = useState(schedulerConfig?.time || "09:00");
  const [schedTz, setSchedTz] = useState(schedulerConfig?.timezone || "Europe/Rome");
  const [schedEuropeOnly, setSchedEuropeOnly] = useState(schedulerConfig?.europe_only ?? true);
  const [schedMinScore, setSchedMinScore] = useState(schedulerConfig?.min_score ?? 70);
  const [schedAutoSweep, setSchedAutoSweep] = useState(schedulerConfig?.auto_sweep ?? true);

  const [reportPreview, setReportPreview] = useState<string>("");
  const [history, setHistory] = useState<ReportLogItem[]>([]);
  const [sendingReport, setSendingReport] = useState(false);

  useEffect(() => {
    if (geminiConfig) {
      setAuthMode(geminiConfig.auth_mode);
      setSelectedModel(geminiConfig.active_model);
      setUseGrounding(geminiConfig.use_search_grounding);
      setCloudProject(geminiConfig.cloud_project);
      setCloudLocation(geminiConfig.cloud_location || "europe-west1");
    }
  }, [geminiConfig]);

  useEffect(() => {
    if (messagingConfig) {
      setTgEnabled(messagingConfig.telegram.enabled);
      setTgChatId(messagingConfig.telegram.chat_id);
      setWaEnabled(messagingConfig.whatsapp.enabled);
      setWaProvider(messagingConfig.whatsapp.provider);
      setWaCmbPhone(messagingConfig.whatsapp.callmebot_phone);
      setWaTwilioFrom(messagingConfig.whatsapp.twilio_from);
      setWaTwilioTo(messagingConfig.whatsapp.twilio_to);
      setWaMetaPhoneId(messagingConfig.whatsapp.meta_phone_id);
      setWaMetaTo(messagingConfig.whatsapp.meta_to);
    }
  }, [messagingConfig]);

  useEffect(() => {
    if (schedulerConfig) {
      setSchedEnabled(schedulerConfig.enabled);
      setSchedTime(schedulerConfig.time);
      setSchedTz(schedulerConfig.timezone);
      setSchedEuropeOnly(schedulerConfig.europe_only);
      setSchedMinScore(schedulerConfig.min_score);
      setSchedAutoSweep(schedulerConfig.auto_sweep);
    }
  }, [schedulerConfig]);

  const loadReportsData = async () => {
    try {
      const [prev, hist] = await Promise.all([fetchReportPreview(), fetchReportHistory()]);
      setReportPreview(prev.report_preview);
      setHistory(hist);
    } catch (e) {
      console.error(e);
    }
  };

  useEffect(() => {
    loadReportsData();
  }, []);

  const handleSaveGemini = async () => {
    try {
      await updateGeminiConfig({
        auth_mode: authMode,
        api_key: apiKeyInput || undefined,
        model_name: selectedModel,
        use_search_grounding: useGrounding,
        cloud_project: cloudProject,
        cloud_location: cloudLocation,
      });
      setApiKeyInput("");
      await onRefreshConfigs();
      onNotify("Configuración de Google Gemini guardada.");
    } catch (err: any) {
      onNotify(`Error guardando Gemini: ${err.message}`);
    }
  };

  const handleTestGemini = async () => {
    setTestingGemini(true);
    setGeminiTestRes(null);
    try {
      if (apiKeyInput.trim()) {
        await handleSaveGemini();
      }
      const res = await testGeminiConnection();
      if (res.ok) {
        setGeminiTestRes({ ok: true, text: `Conectado a ${res.model} (${res.latency_ms} ms)` });
      } else {
        setGeminiTestRes({ ok: false, text: res.error || "Error de conexión" });
      }
    } finally {
      setTestingGemini(false);
    }
  };

  const handleSaveMessaging = async () => {
    try {
      await updateMessagingConfig({
        telegram_enabled: tgEnabled,
        telegram_bot_token: tgToken || undefined,
        telegram_chat_id: tgChatId,
        whatsapp_enabled: waEnabled,
        whatsapp_provider: waProvider,
        whatsapp_callmebot_phone: waCmbPhone,
        whatsapp_callmebot_apikey: waCmbKey || undefined,
        whatsapp_twilio_sid: waTwilioSid || undefined,
        whatsapp_twilio_token: waTwilioToken || undefined,
        whatsapp_twilio_from: waTwilioFrom,
        whatsapp_twilio_to: waTwilioTo,
        whatsapp_meta_phone_id: waMetaPhoneId,
        whatsapp_meta_token: waMetaToken || undefined,
        whatsapp_meta_to: waMetaTo,
      });
      setTgToken("");
      setWaCmbKey("");
      setWaTwilioSid("");
      setWaTwilioToken("");
      setWaMetaToken("");
      await onRefreshConfigs();
      onNotify("Configuración de Telegram & WhatsApp guardada.");
    } catch (err: any) {
      onNotify(`Error guardando mensajería: ${err.message}`);
    }
  };

  const handleDetectTelegram = async () => {
    setDetectingTg(true);
    try {
      const res = await detectTelegramChatId(tgToken || undefined);
      if (res.ok && res.chat_id) {
        setTgChatId(res.chat_id);
        await onRefreshConfigs();
        onNotify(`Chat ID detectado automáticamente (${res.user}): ${res.chat_id}`);
      } else {
        onNotify(res.error || "No se pudo detectar el Chat ID");
      }
    } finally {
      setDetectingTg(false);
    }
  };

  const handleTestChannel = async (ch: "telegram" | "whatsapp") => {
    if (ch === "telegram") setTestingTg(true);
    else setTestingWa(true);
    try {
      await handleSaveMessaging();
      const res = await testMessagingChannel(ch);
      if (res.ok) onNotify(`Mensaje de prueba enviado con éxito por ${ch.toUpperCase()}.`);
      else onNotify(`Error enviando por ${ch}: ${res.error}`);
    } finally {
      if (ch === "telegram") setTestingTg(false);
      else setTestingWa(false);
    }
  };

  const handleSaveScheduler = async () => {
    try {
      await updateSchedulerConfig({
        enabled: schedEnabled,
        time: schedTime,
        timezone: schedTz,
        europe_only: schedEuropeOnly,
        min_score: schedMinScore,
        auto_sweep: schedAutoSweep,
      });
      await onRefreshConfigs();
      const prev = await fetchReportPreview(schedEuropeOnly, schedMinScore);
      setReportPreview(prev.report_preview);
      onNotify("Programación de reporte diario actualizada.");
    } catch (err: any) {
      onNotify(`Error actualizando programación: ${err.message}`);
    }
  };

  const handleSendReportNow = async (sweepFirst: boolean) => {
    setSendingReport(true);
    try {
      const res = await sendReportNow(sweepFirst);
      setReportPreview(res.report_preview);
      await loadReportsData();
      if (res.status === "sent") {
        const chNames = Object.keys(res.channels || {}).map((c) => c.toUpperCase()).join(" + ");
        onNotify(`Reporte enviado con éxito por ${chNames} (${res.jobs_included} vacantes).`);
      } else if (res.status === "preview_only") {
        onNotify("Solo vista previa: activa la casilla 'Activo' en Telegram o WhatsApp y guarda primero.");
      } else {
        const errDetail = Object.entries(res.channels || {})
          .map(([k, v]: [string, any]) => `${k}: ${v?.error || "error"}`)
          .join(" | ");
        onNotify(`Error enviando reporte (${res.status}): ${errDetail}`);
      }
    } catch (err: any) {
      onNotify(`Error enviando reporte: ${err.message}`);
    } finally {
      setSendingReport(false);
    }
  };

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-7 space-y-6">
      <div>
        <h1 className="text-2xl font-black text-white tracking-tight">
          Google Gemini & Reportes Diarios (Telegram / WhatsApp)
        </h1>
        <p className="text-xs text-slate-400 mt-1">
          Configura tu conexión exclusiva con Google Gemini y automatiza el envío diario de oportunidades europeas a tu móvil mientras la app esté ejecutándose.
        </p>
      </div>

      {/* SECTION 1: GOOGLE GEMINI ONLY */}
      <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-sky-500/15 border border-sky-500/30 flex items-center justify-center text-sky-400">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Motor IA: Google Gemini (Exclusivo)</h2>
              <p className="text-xs text-slate-400">
                Conéctate mediante API Key de Google AI Studio o mediante Google Cloud Vertex AI (ADC).
              </p>
            </div>
          </div>

          <div className="flex items-center gap-1.5 bg-slate-950 p-1 rounded-xl border border-slate-800 text-xs">
            <button
              onClick={() => setAuthMode("api_key")}
              className={`px-3 py-1.5 rounded-lg font-semibold ${
                authMode === "api_key" ? "bg-sky-500/20 text-sky-300 border border-sky-500/40" : "text-slate-400"
              }`}
            >
              API Key (AI Studio)
            </button>
            <button
              onClick={() => setAuthMode("vertex_adc")}
              className={`px-3 py-1.5 rounded-lg font-semibold ${
                authMode === "vertex_adc" ? "bg-sky-500/20 text-sky-300 border border-sky-500/40" : "text-slate-400"
              }`}
            >
              Google Cloud Vertex AI (ADC)
            </button>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {authMode === "api_key" ? (
            <div className="space-y-1.5">
              <label className="text-xs font-semibold text-slate-300 flex items-center gap-1.5">
                <KeyRound className="h-3.5 w-3.5 text-sky-400" />
                Google Gemini API Key
                {geminiConfig?.has_api_key && (
                  <span className="font-mono text-[10px] text-emerald-400 ml-1">
                    (guardada: {geminiConfig.api_key_masked})
                  </span>
                )}
              </label>
              <input
                type="password"
                value={apiKeyInput}
                onChange={(e) => setApiKeyInput(e.target.value)}
                placeholder="Pega una nueva GEMINI_API_KEY (o déjalo vacío para mantener la actual)"
                className="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-100 font-mono focus:outline-none focus:border-sky-500"
              />
            </div>
          ) : (
            <div className="grid grid-cols-2 gap-3">
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">GCP Project ID</label>
                <input
                  type="text"
                  value={cloudProject}
                  onChange={(e) => setCloudProject(e.target.value)}
                  placeholder="mi-proyecto-gcp"
                  className="w-full px-3 py-2.5 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-100 font-mono"
                />
              </div>
              <div className="space-y-1.5">
                <label className="text-xs font-semibold text-slate-300">Región Vertex AI</label>
                <input
                  type="text"
                  value={cloudLocation}
                  onChange={(e) => setCloudLocation(e.target.value)}
                  placeholder="europe-west1"
                  className="w-full px-3 py-2.5 rounded-xl bg-slate-950 border border-slate-800 text-xs text-slate-100 font-mono"
                />
              </div>
            </div>
          )}

          <div className="space-y-1.5">
            <label className="text-xs font-semibold text-slate-300">Modelo Google Gemini Activo</label>
            <select
              value={selectedModel}
              onChange={(e) => setSelectedModel(e.target.value)}
              className="w-full px-3.5 py-2.5 rounded-xl bg-slate-950 border border-slate-800 text-xs text-sky-300 font-mono focus:outline-none focus:border-sky-500"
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
        </div>

        <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
          <input
            type="checkbox"
            checked={useGrounding}
            onChange={(e) => setUseGrounding(e.target.checked)}
            className="accent-sky-400 rounded"
          />
          Activar Google Search Grounding nativo de Gemini (opcional — requiere plan con billing; la búsqueda libre DuckDuckGo + ATS siempre está activa)
        </label>

        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={handleSaveGemini}
            className="px-4 py-2 rounded-xl bg-sky-500 hover:bg-sky-400 text-slate-950 font-bold text-xs"
          >
            Guardar Configuración Gemini
          </button>
          <button
            onClick={handleTestGemini}
            disabled={testingGemini}
            className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 font-semibold text-xs"
          >
            {testingGemini ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Radio className="h-3.5 w-3.5 text-sky-400" />}
            Probar Conexión Gemini
          </button>

          {geminiTestRes && (
            <span
              className={`inline-flex items-center gap-1.5 text-xs font-medium px-3 py-1.5 rounded-lg ${
                geminiTestRes.ok
                  ? "bg-emerald-950/70 text-emerald-300 border border-emerald-800/60"
                  : "bg-rose-950/70 text-rose-300 border border-rose-800/60"
              }`}
            >
              {geminiTestRes.ok ? <CheckCircle2 className="h-3.5 w-3.5" /> : <AlertCircle className="h-3.5 w-3.5" />}
              {geminiTestRes.text}
            </span>
          )}
        </div>
      </section>

      {/* SECTION 2: TELEGRAM & WHATSAPP */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Telegram Card */}
        <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-cyan-500/15 border border-cyan-500/30 flex items-center justify-center text-cyan-400">
                <Send className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-white">Telegram Bot</h2>
                <p className="text-[11px] text-slate-400">Crea un bot en @BotFather, envía /start y detecta tu Chat ID.</p>
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={tgEnabled}
                onChange={(e) => setTgEnabled(e.target.checked)}
                className="accent-cyan-400"
              />
              Activo
            </label>
          </div>

          <div className="space-y-3">
            <div className="space-y-1">
              <label className="text-xs text-slate-300 font-medium">
                Bot Token {messagingConfig?.telegram.has_bot_token && <span className="font-mono text-[10px] text-emerald-400">({messagingConfig.telegram.bot_token_masked})</span>}
              </label>
              <input
                type="password"
                value={tgToken}
                onChange={(e) => setTgToken(e.target.value)}
                placeholder="123456789:AAH..."
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
              />
            </div>

            <div className="space-y-1">
              <label className="text-xs text-slate-300 font-medium">Chat ID</label>
              <div className="flex gap-2">
                <input
                  type="text"
                  value={tgChatId}
                  onChange={(e) => setTgChatId(e.target.value)}
                  placeholder="Ej: 123456789"
                  className="flex-1 px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
                />
                <button
                  onClick={handleDetectTelegram}
                  disabled={detectingTg}
                  className="px-3 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-cyan-300 text-xs font-semibold border border-slate-700 shrink-0"
                >
                  {detectingTg ? "Buscando..." : "Detectar ID"}
                </button>
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2 pt-2">
            <button
              onClick={handleSaveMessaging}
              className="px-3.5 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-bold text-xs"
            >
              Guardar Telegram
            </button>
            <button
              onClick={() => handleTestChannel("telegram")}
              disabled={testingTg}
              className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-semibold"
            >
              {testingTg ? "Enviando..." : "Enviar Prueba"}
            </button>
          </div>
        </section>

        {/* WhatsApp Card */}
        <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2.5">
              <div className="h-9 w-9 rounded-xl bg-emerald-500/15 border border-emerald-500/30 flex items-center justify-center text-emerald-400">
                <MessageCircle className="h-4 w-4" />
              </div>
              <div>
                <h2 className="text-sm font-bold text-white">WhatsApp</h2>
                <p className="text-[11px] text-slate-400">Elige CallMeBot (gratis en 1 min), Twilio o Meta Cloud API.</p>
              </div>
            </div>
            <label className="flex items-center gap-2 text-xs font-semibold text-slate-200 cursor-pointer">
              <input
                type="checkbox"
                checked={waEnabled}
                onChange={(e) => setWaEnabled(e.target.checked)}
                className="accent-emerald-400"
              />
              Activo
            </label>
          </div>

          <div className="flex items-center gap-1 bg-slate-950 p-1 rounded-xl border border-slate-800 text-[11px]">
            {(
              [
                ["callmebot", "CallMeBot (Gratis)"],
                ["twilio", "Twilio"],
                ["meta", "Meta Cloud API"],
              ] as const
            ).map(([id, label]) => (
              <button
                key={id}
                onClick={() => setWaProvider(id)}
                className={`flex-1 py-1.5 rounded-lg font-semibold ${
                  waProvider === id ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40" : "text-slate-400"
                }`}
              >
                {label}
              </button>
            ))}
          </div>

          {waProvider === "callmebot" && (
            <div className="space-y-2.5">
              <p className="text-[11px] text-slate-400 bg-slate-950/80 border border-slate-800 p-2.5 rounded-xl">
                Paso rápido: Guarda <strong className="text-emerald-300">+34 644 91 07 79</strong> en tus contactos (verifica el número vigente en{" "}
                <a href="https://www.callmebot.com/blog/free-api-whatsapp-messages/" target="_blank" rel="noreferrer" className="text-cyan-400 underline">callmebot.com</a>
                ) y envíale por WhatsApp:{" "}
                <code className="text-cyan-300">I allow callmebot to send me messages</code> para recibir tu API key gratis.
              </p>
              <div className="grid grid-cols-2 gap-2.5">
                <input
                  type="text"
                  value={waCmbPhone}
                  onChange={(e) => setWaCmbPhone(e.target.value)}
                  placeholder="+393444842414"
                  className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
                />
                <input
                  type="password"
                  value={waCmbKey}
                  onChange={(e) => setWaCmbKey(e.target.value)}
                  placeholder={messagingConfig?.whatsapp.has_callmebot_apikey ? "API Key guardada" : "CallMeBot API Key"}
                  className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
                />
              </div>
            </div>
          )}

          {waProvider === "twilio" && (
            <div className="grid grid-cols-2 gap-2.5">
              <input
                type="password"
                value={waTwilioSid}
                onChange={(e) => setWaTwilioSid(e.target.value)}
                placeholder={messagingConfig?.whatsapp.twilio_sid_masked || "Account SID"}
                className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
              />
              <input
                type="password"
                value={waTwilioToken}
                onChange={(e) => setWaTwilioToken(e.target.value)}
                placeholder={messagingConfig?.whatsapp.has_twilio_token ? "Auth Token guardado" : "Auth Token"}
                className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
              />
              <input
                type="text"
                value={waTwilioFrom}
                onChange={(e) => setWaTwilioFrom(e.target.value)}
                placeholder="whatsapp:+14155238886"
                className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
              />
              <input
                type="text"
                value={waTwilioTo}
                onChange={(e) => setWaTwilioTo(e.target.value)}
                placeholder="whatsapp:+39..."
                className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
              />
            </div>
          )}

          {waProvider === "meta" && (
            <div className="space-y-2.5">
              <div className="grid grid-cols-2 gap-2.5">
                <input
                  type="text"
                  value={waMetaPhoneId}
                  onChange={(e) => setWaMetaPhoneId(e.target.value)}
                  placeholder="Phone Number ID"
                  className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
                />
                <input
                  type="text"
                  value={waMetaTo}
                  onChange={(e) => setWaMetaTo(e.target.value)}
                  placeholder="Destino ej: 393444842414"
                  className="px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
                />
              </div>
              <input
                type="password"
                value={waMetaToken}
                onChange={(e) => setWaMetaToken(e.target.value)}
                placeholder={messagingConfig?.whatsapp.has_meta_token ? "Access Token guardado" : "Meta Permanent Access Token"}
                className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-xs font-mono text-slate-100"
              />
            </div>
          )}

          <div className="flex items-center gap-2 pt-2">
            <button
              onClick={handleSaveMessaging}
              className="px-3.5 py-2 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 font-bold text-xs"
            >
              Guardar WhatsApp
            </button>
            <button
              onClick={() => handleTestChannel("whatsapp")}
              disabled={testingWa}
              className="px-3.5 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 text-xs font-semibold"
            >
              {testingWa ? "Enviando..." : "Enviar Prueba"}
            </button>
          </div>
        </section>
      </div>

      {/* SECTION 3: DAILY AUTOMATED REPORT SCHEDULER & PREVIEW */}
      <section className="rounded-2xl border border-slate-800 bg-slate-900/60 p-6 space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="h-9 w-9 rounded-xl bg-amber-500/15 border border-amber-500/30 flex items-center justify-center text-amber-400">
              <BellRing className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-base font-bold text-white">Reporte Diario Automático</h2>
              <p className="text-xs text-slate-400">
                Mientras la aplicación esté en ejecución, el agente realiza un barrido fresco y te envía el resumen a la hora programada.
              </p>
            </div>
          </div>

          <label className="flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-950 border border-slate-800 text-xs font-bold text-white cursor-pointer">
            <input
              type="checkbox"
              checked={schedEnabled}
              onChange={(e) => setSchedEnabled(e.target.checked)}
              className="accent-amber-400"
            />
            Activar Envío Diario
          </label>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 text-xs">
          <div className="space-y-1">
            <label className="text-slate-300 font-semibold flex items-center gap-1">
              <Clock className="h-3.5 w-3.5 text-amber-400" />
              Hora del Reporte (24h)
            </label>
            <input
              type="time"
              value={schedTime}
              onChange={(e) => setSchedTime(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 font-mono text-slate-100"
            />
          </div>

          <div className="space-y-1">
            <label className="text-slate-300 font-semibold">Zona Horaria</label>
            <select
              value={schedTz}
              onChange={(e) => setSchedTz(e.target.value)}
              className="w-full px-3 py-2 rounded-xl bg-slate-950 border border-slate-800 text-slate-100"
            >
              <option value="Europe/Rome">Europe/Rome (Italia / CET)</option>
              <option value="Europe/Berlin">Europe/Berlin (Alemania)</option>
              <option value="Europe/Zurich">Europe/Zurich (Suiza)</option>
              <option value="Europe/London">Europe/London (UK)</option>
              <option value="UTC">UTC</option>
            </select>
          </div>

          <div className="space-y-1">
            <label className="text-slate-300 font-semibold">
              Match Mínimo: <span className="font-mono text-cyan-400">{schedMinScore}%</span>
            </label>
            <input
              type="range"
              min="50"
              max="90"
              step="5"
              value={schedMinScore}
              onChange={(e) => setSchedMinScore(Number(e.target.value))}
              className="w-full accent-cyan-400 mt-2"
            />
          </div>

          <div className="flex flex-col justify-center gap-2">
            <label className="flex items-center gap-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={schedEuropeOnly}
                onChange={(e) => setSchedEuropeOnly(e.target.checked)}
                className="accent-cyan-400"
              />
              Solo vacantes en Europa 🇪🇺
            </label>
            <label className="flex items-center gap-2 text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={schedAutoSweep}
                onChange={(e) => setSchedAutoSweep(e.target.checked)}
                className="accent-cyan-400"
              />
              Ejecutar barrido antes del reporte
            </label>
          </div>
        </div>

        {schedulerConfig?.next_run_iso && (
          <div className="text-xs text-emerald-300 font-mono bg-emerald-950/40 border border-emerald-800/50 px-3.5 py-2 rounded-xl inline-block">
            Próximo envío programado: {new Date(schedulerConfig.next_run_iso).toLocaleString()}
          </div>
        )}

        <div className="flex flex-wrap items-center gap-3">
          <button
            onClick={handleSaveScheduler}
            className="px-4 py-2 rounded-xl bg-amber-400 hover:bg-amber-300 text-slate-950 font-bold text-xs"
          >
            Guardar Programación
          </button>
          <button
            onClick={() => handleSendReportNow(false)}
            disabled={sendingReport}
            className="flex items-center gap-2 px-4 py-2 rounded-xl bg-cyan-500 hover:bg-cyan-400 disabled:bg-slate-800 text-slate-950 font-bold text-xs"
          >
            {sendingReport ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Send className="h-3.5 w-3.5" />}
            Enviar Reporte Ahora
          </button>
          <button
            onClick={() => handleSendReportNow(true)}
            disabled={sendingReport}
            className="flex items-center gap-2 px-4 py-2 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 font-semibold text-xs"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${sendingReport ? "animate-spin" : ""}`} />
            Barrer Europa + Enviar Reporte
          </button>
        </div>

        {/* Report Preview & History */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-5 pt-3 border-t border-slate-800/80">
          <div className="space-y-2">
            <div className="text-xs font-bold text-slate-300 flex items-center gap-1.5">
              <Eye className="h-3.5 w-3.5 text-cyan-400" />
              Vista Previa del Mensaje Diario
            </div>
            <pre className="p-4 rounded-xl bg-slate-950 border border-slate-800 text-[11px] text-slate-300 whitespace-pre-wrap font-sans max-h-72 overflow-y-auto leading-relaxed">
              {reportPreview || "Aún no hay vacantes para previsualizar. Ejecuta un barrido primero."}
            </pre>
          </div>

          <div className="space-y-2">
            <div className="text-xs font-bold text-slate-300">Historial de Envíos</div>
            <div className="space-y-2 max-h-72 overflow-y-auto">
              {history.length === 0 ? (
                <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-800 text-xs text-slate-500">
                  Sin envíos registrados todavía.
                </div>
              ) : (
                history.map((item) => (
                  <div key={item.id} className="p-3 rounded-xl bg-slate-950 border border-slate-800 text-xs flex items-center justify-between gap-2">
                    <div>
                      <div className="font-semibold text-slate-200">
                        #{item.id} · {item.trigger_type === "scheduled" ? "Programado" : "Manual"} ({item.jobs_included} vacantes)
                      </div>
                      <div className="text-[11px] text-slate-500 font-mono">
                        {new Date(item.created_at).toLocaleString()}
                      </div>
                    </div>
                    <span
                      className={`px-2 py-0.5 rounded-full text-[10px] font-mono font-bold ${
                        item.status === "sent"
                          ? "bg-emerald-500/15 text-emerald-300 border border-emerald-500/30"
                          : item.status === "preview_only"
                          ? "bg-slate-800 text-slate-300 border border-slate-700"
                          : "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                      }`}
                    >
                      {item.status}
                    </span>
                  </div>
                ))
              )}
            </div>
          </div>
        </div>
      </section>
    </div>
  );
};
