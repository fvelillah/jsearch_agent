import React, { useEffect, useState } from "react";
import { NavbarModelSelector } from "./components/NavbarModelSelector";
import { FeedView } from "./components/FeedView";
import { ChatView } from "./components/ChatView";
import { TableView } from "./components/TableView";
import { JobDetailDrawer } from "./components/JobDetailDrawer";
import { Job, ModelConfig } from "./types";
import { 
  fetchJobs, 
  fetchModelConfig, 
  triggerSweep, 
  updateJobStatus, 
  updateModelConfig 
} from "./api/client";

export const App: React.FC = () => {
  const [currentView, setCurrentView] = useState<"feed" | "chat" | "table">("feed");
  const [jobs, setJobs] = useState<Job[]>([]);
  const [modelConfig, setModelConfig] = useState<ModelConfig | null>(null);
  const [selectedJobForDrawer, setSelectedJobForDrawer] = useState<Job | null>(null);
  const [activeJobForChat, setActiveJobForChat] = useState<Job | null>(null);
  const [isSweeping, setIsSweeping] = useState(false);
  const [toastMessage, setToastMessage] = useState<string | null>(null);

  const loadData = async () => {
    try {
      const [fetchedJobs, cfg] = await Promise.all([
        fetchJobs({ limit: 150 }),
        fetchModelConfig(),
      ]);
      setJobs(fetchedJobs);
      setModelConfig(cfg);
    } catch (err) {
      console.error("Error loading initial data:", err);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const showToast = (msg: string) => {
    setToastMessage(msg);
    setTimeout(() => setToastMessage(null), 4000);
  };

  const handleTriggerSweep = async () => {
    setIsSweeping(true);
    try {
      const res = await triggerSweep();
      showToast(res.message);
      await loadData();
    } catch (err: any) {
      showToast(`Error al ejecutar barrido: ${err.message}`);
    } finally {
      setIsSweeping(false);
    }
  };

  const handleUpdateModel = async (provider: "local" | "api" | "hybrid", modelName?: string) => {
    try {
      const updated = await updateModelConfig(provider, modelName);
      setModelConfig(updated);
      showToast(`Modelo actualizado: ${provider.toUpperCase()} (${updated.active_model_name})`);
    } catch (err: any) {
      showToast(`Error al cambiar modelo: ${err.message}`);
    }
  };

  const handleUpdateStatus = async (jobId: number, status: string) => {
    try {
      await updateJobStatus(jobId, status);
      setJobs((prev) =>
        prev.map((j) => (j.id === jobId ? { ...j, status: status as any } : j))
      );
      if (selectedJobForDrawer?.id === jobId) {
        setSelectedJobForDrawer((prev) => (prev ? { ...prev, status: status as any } : null));
      }
    } catch (err: any) {
      console.error("Error updating job status:", err);
    }
  };

  const handleOpenInChat = (job: Job) => {
    setActiveJobForChat(job);
    setCurrentView("chat");
  };

  return (
    <div className="min-h-screen bg-[#090d16] text-slate-100 flex flex-col font-sans">
      
      {/* Top Fixed Bar with Model Switcher & Sweep Button */}
      <NavbarModelSelector
        currentView={currentView}
        onSelectView={setCurrentView}
        modelConfig={modelConfig}
        onUpdateModel={handleUpdateModel}
        onTriggerSweep={handleTriggerSweep}
        isSweeping={isSweeping}
        totalJobs={jobs.length}
      />

      {/* Floating Toast Notification */}
      {toastMessage && (
        <div className="fixed bottom-6 right-6 z-50 bg-slate-900 border border-cyan-500/40 text-slate-100 px-4 py-3 rounded-xl shadow-2xl text-xs font-semibold flex items-center gap-2.5 animate-in fade-in slide-in-from-bottom-2">
          <span className="h-2 w-2 rounded-full bg-cyan-400 animate-pulse" />
          <span>{toastMessage}</span>
        </div>
      )}

      {/* Main Content Area */}
      <main className="flex-1">
        {currentView === "feed" && (
          <FeedView
            jobs={jobs}
            onOpenInChat={handleOpenInChat}
            onUpdateStatus={handleUpdateStatus}
            onSelectJobForDetail={setSelectedJobForDrawer}
          />
        )}

        {currentView === "chat" && (
          <ChatView
            activeJob={activeJobForChat}
            onClearActiveJob={() => setActiveJobForChat(null)}
            onJobAddedToTable={loadData}
          />
        )}

        {currentView === "table" && (
          <TableView
            jobs={jobs}
            onSelectJobForDetail={setSelectedJobForDrawer}
            onUpdateStatus={handleUpdateStatus}
          />
        )}
      </main>

      {/* Slide-over Job Detail Drawer */}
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

