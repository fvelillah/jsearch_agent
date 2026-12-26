import React, { useCallback, useEffect, useState } from "react";
import { TopNavbar, AppView } from "./components/TopNavbar";
import { DashboardFeedView } from "./components/DashboardFeedView";
import { AgentChatView } from "./components/AgentChatView";
import { JobExplorerTable } from "./components/JobExplorerTable";
import { JobDetailDrawer } from "./components/JobDetailDrawer";
import { SettingsReportsView } from "./components/SettingsReportsView";
import {
  DashboardStats,
  GeminiConfig,
  Job,
  MessagingConfig,
  SchedulerConfig,
} from "./types";
import {
  fetchGeminiConfig,
  fetchJobs,
  fetchMessagingConfig,
  fetchSchedulerConfig,
  fetchStats,
  triggerSweep,
  updateGeminiConfig,
  updateJobStatus,
} from "./api/client";

export const App: React.FC = () => {
  const [currentView, setCurrentView] = useState<AppView>("feed");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [geminiConfig, setGeminiConfig] = useState<GeminiConfig | null>(null);
  const [messagingConfig, setMessagingConfig] = useState<MessagingConfig | null>(null);
  const [schedulerConfig, setSchedulerConfig] = useState<SchedulerConfig | null>(null);

  const [selectedJobForDrawer, setSelectedJobForDrawer] = useState<Job | null>(null);
  const [activeJobForChat, setActiveJobForChat] = useState<Job | null>(null);
  const [isSweeping, setIsSweeping] = useState(false);
  const [toast, setToast] = useState<string | null>(null);

  const notify = (msg: string) => {
    setToast(msg);
    setTimeout(() => setToast(null), 4500);
  };

  const refreshAll = useCallback(async () => {
    try {
      const [j, st, gem, msg, sched] = await Promise.all([
        fetchJobs({ limit: 200 }),
        fetchStats(),
        fetchGeminiConfig(),
        fetchMessagingConfig(),
        fetchSchedulerConfig(),
      ]);
      setJobs(j);
      setStats(st);
      setGeminiConfig(gem);
      setMessagingConfig(msg);
      setSchedulerConfig(sched);
    } catch (err) {
      console.error("Failed loading dashboard state:", err);
    }
  }, []);

  const refreshConfigsOnly = useCallback(async () => {
    try {
      const [gem, msg, sched] = await Promise.all([
        fetchGeminiConfig(),
        fetchMessagingConfig(),
        fetchSchedulerConfig(),
      ]);
      setGeminiConfig(gem);
      setMessagingConfig(msg);
      setSchedulerConfig(sched);
    } catch (err) {
      console.error(err);
    }
  }, []);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  const handleChangeGeminiModel = async (modelName: string) => {
    try {
      const updated = await updateGeminiConfig({ model_name: modelName });
      setGeminiConfig(updated);
      notify(`Modelo Google Gemini activo: ${updated.active_model}`);
    } catch (err: any) {
      notify(`Error cambiando modelo Gemini: ${err.message}`);
    }
  };

  const handleTriggerSweep = async () => {
    setIsSweeping(true);
    try {
      const res = await triggerSweep({ europe_only: false, include_web_search: true, max_new_jobs: 35 });
      notify(res.message);
      await refreshAll();
    } catch (err: any) {
      notify(`Error en barrido: ${err.message}`);
    } finally {
      setIsSweeping(false);
    }
  };

  const handleUpdateStatus = async (jobId: number, status: string) => {
    try {
      await updateJobStatus(jobId, status);
      setJobs((prev) => prev.map((j) => (j.id === jobId ? { ...j, status: status as any } : j)));
      if (selectedJobForDrawer?.id === jobId) {
        setSelectedJobForDrawer((prev) => (prev ? { ...prev, status: status as any } : null));
      }
      const st = await fetchStats();
      setStats(st);
    } catch (err) {
      console.error(err);
    }
  };

  const handleOpenInChat = (job: Job) => {
    setActiveJobForChat(job);
    setCurrentView("chat");
  };

  return (
    <div className="min-h-screen bg-[#090d16] text-slate-100 flex flex-col">
      <TopNavbar
        currentView={currentView}
        onSelectView={setCurrentView}
        geminiConfig={geminiConfig}
        schedulerConfig={schedulerConfig}
        onChangeGeminiModel={handleChangeGeminiModel}
        onTriggerSweep={handleTriggerSweep}
        isSweeping={isSweeping}
        totalJobs={stats?.total_jobs ?? jobs.length}
      />

      {toast && (
        <div className="fixed bottom-6 right-6 z-50 max-w-md bg-slate-900 border border-cyan-500/40 text-slate-100 px-4 py-3 rounded-xl shadow-2xl text-xs font-semibold flex items-center gap-2.5">
          <span className="h-2 w-2 rounded-full bg-cyan-400 animate-pulse shrink-0" />
          <span>{toast}</span>
        </div>
      )}

      <main className="flex-1">
        {currentView === "feed" && (
          <DashboardFeedView
            jobs={jobs}
            stats={stats}
            onOpenInChat={handleOpenInChat}
            onUpdateStatus={handleUpdateStatus}
            onSelectJobForDetail={setSelectedJobForDrawer}
            onRefreshAll={refreshAll}
            onNotify={notify}
          />
        )}

        {currentView === "chat" && (
          <AgentChatView
            activeJob={activeJobForChat}
            onClearActiveJob={() => setActiveJobForChat(null)}
            onJobsUpdated={refreshAll}
          />
        )}

        {currentView === "table" && (
          <JobExplorerTable
            jobs={jobs}
            onSelectJobForDetail={setSelectedJobForDrawer}
            onUpdateStatus={handleUpdateStatus}
          />
        )}

        {currentView === "settings" && (
          <SettingsReportsView
            geminiConfig={geminiConfig}
            messagingConfig={messagingConfig}
            schedulerConfig={schedulerConfig}
            onRefreshConfigs={refreshConfigsOnly}
            onNotify={notify}
          />
        )}
      </main>

      <JobDetailDrawer
        job={selectedJobForDrawer}
        onClose={() => setSelectedJobForDrawer(null)}
        onUpdateStatus={handleUpdateStatus}
        onOpenInChat={handleOpenInChat}
      />
    </div>
  );
};

export default App;
