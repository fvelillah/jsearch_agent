import React, { useMemo, useState } from "react";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getFilteredRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  SortingState,
  useReactTable,
} from "@tanstack/react-table";
import { 
  Building2, 
  MapPin, 
  ExternalLink, 
  Search, 
  Filter, 
  ArrowUpDown, 
  ChevronLeft, 
  ChevronRight,
  Eye,
  SlidersHorizontal
} from "lucide-react";
import { Job } from "../types";

interface TableViewProps {
  jobs: Job[];
  onSelectJobForDetail: (job: Job) => void;
  onUpdateStatus: (jobId: number, status: string) => Promise<void>;
}

export const TableView: React.FC<TableViewProps> = ({
  jobs,
  onSelectJobForDetail,
  onUpdateStatus,
}) => {
  // Filter States
  const [globalSearch, setGlobalSearch] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [domainFilter, setDomainFilter] = useState("All");
  const [tierFilter, setTierFilter] = useState("All");
  const [locationTypeFilter, setLocationTypeFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");
  const [sorting, setSorting] = useState<SortingState>([
    { id: "score", desc: true },
  ]);

  const filteredData = useMemo(() => {
    return jobs.filter((job) => {
      const score = job.evaluation?.match_score || 0;
      if (score < minScore) return false;

      if (domainFilter !== "All" && job.domain_category !== domainFilter) return false;
      if (tierFilter !== "All" && job.company_tier !== tierFilter) return false;
      if (locationTypeFilter !== "All" && job.location_type !== locationTypeFilter) return false;
      if (statusFilter !== "All" && job.status !== statusFilter) return false;

      if (globalSearch.trim()) {
        const query = globalSearch.toLowerCase();
        const skillsText = (job.evaluation?.matched_skills || []).join(" ").toLowerCase();
        const target = `${job.title} ${job.company} ${job.description} ${skillsText}`.toLowerCase();
        if (!target.includes(query)) return false;
      }

      return true;
    });
  }, [jobs, minScore, domainFilter, tierFilter, locationTypeFilter, statusFilter, globalSearch]);

  const columnHelper = createColumnHelper<Job>();

  const columns = useMemo(
    () => [
      // 1. Score
      columnHelper.accessor((row) => row.evaluation?.match_score || 0, {
        id: "score",
        header: ({ column }) => (
          <button
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
            className="flex items-center gap-1.5 font-bold hover:text-white"
          >
            <span>Score</span>
            <ArrowUpDown className="h-3 w-3" />
          </button>
        ),
        cell: (info) => {
          const score = info.getValue();
          let color = "text-slate-400 bg-slate-800/40 border-slate-700";
          if (score >= 80) color = "text-emerald-400 bg-emerald-500/10 border-emerald-500/30";
          else if (score >= 60) color = "text-amber-400 bg-amber-500/10 border-amber-500/30";

          return (
            <div className={`inline-flex items-center justify-center font-mono font-black text-xs px-2.5 py-1 rounded-lg border ${color}`}>
              {score}%
            </div>
          );
        },
      }),

      // 2. Position & Company
      columnHelper.accessor("title", {
        header: "Posición & Empresa",
        cell: (info) => {
          const job = info.row.original;
          return (
            <div className="space-y-0.5">
              <div 
                onClick={() => onSelectJobForDetail(job)}
                className="font-bold text-white hover:text-cyan-300 transition-colors cursor-pointer text-xs sm:text-sm line-clamp-1"
              >
                {job.title}
              </div>
              <div className="flex items-center gap-2 text-xs text-slate-400">
                <span className="flex items-center gap-1 font-medium">
                  <Building2 className="h-3 w-3 text-slate-500" />
                  {job.company}
                </span>
                <span className="text-[10px] px-1.5 py-0.2 rounded bg-slate-800 text-slate-300">
                  {job.company_tier}
                </span>
              </div>
            </div>
          );
        },
      }),

      // 3. Domain Category
      columnHelper.accessor("domain_category", {
        header: "Dominio",
        cell: (info) => (
          <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-300">
            {info.getValue() || "Physical AI"}
          </span>
        ),
      }),

      // 4. Location & Modality
      columnHelper.accessor("location", {
        header: "Ubicación",
        cell: (info) => {
          const job = info.row.original;
          return (
            <div className="text-xs space-y-0.5">
              <div className="text-slate-300 flex items-center gap-1 line-clamp-1">
                <MapPin className="h-3 w-3 text-slate-500 shrink-0" />
                {job.location}
              </div>
              <div className="text-[10px] text-slate-500 font-mono">
                {job.location_type}
              </div>
            </div>
          );
        },
      }),

      // 5. Application Status
      columnHelper.accessor("status", {
        header: "Estado",
        cell: (info) => {
          const job = info.row.original;
          const statusColors: Record<string, string> = {
            new: "bg-slate-800 text-slate-300 border-slate-700",
            saved: "bg-cyan-500/15 text-cyan-300 border-cyan-500/30",
            applied: "bg-blue-500/15 text-blue-300 border-blue-500/30",
            interviewing: "bg-emerald-500/15 text-emerald-300 border-emerald-500/30",
            rejected: "bg-rose-500/15 text-rose-300 border-rose-500/30",
          };

          return (
            <select
              value={job.status}
              onChange={(e) => onUpdateStatus(job.id, e.target.value)}
              className={`text-[11px] font-medium font-mono px-2 py-1 rounded-md border focus:outline-none cursor-pointer ${
                statusColors[job.status] || statusColors.new
              }`}
            >
              <option value="new" className="bg-slate-900 text-slate-200">Nueva</option>
              <option value="saved" className="bg-slate-900 text-cyan-200">Guardada</option>
              <option value="applied" className="bg-slate-900 text-blue-200">Aplicada</option>
              <option value="interviewing" className="bg-slate-900 text-emerald-200">Entrevista</option>
              <option value="rejected" className="bg-slate-900 text-rose-200">Descartada</option>
            </select>
          );
        },
      }),

      // 6. Actions
      columnHelper.display({
        id: "actions",
        header: "Acciones",
        cell: (info) => {
          const job = info.row.original;
          return (
            <div className="flex items-center gap-1.5">
              <button
                onClick={() => onSelectJobForDetail(job)}
                className="p-1.5 rounded-lg bg-slate-800/80 hover:bg-slate-700 text-slate-300 hover:text-white transition-colors"
                title="Abrir Drawer de Detalle y Adaptar CV"
              >
                <Eye className="h-3.5 w-3.5" />
              </button>
              <a
                href={job.url}
                target="_blank"
                rel="noopener noreferrer"
                className="p-1.5 rounded-lg bg-slate-800/80 hover:bg-slate-700 text-slate-300 hover:text-white transition-colors"
                title="Abrir oferta original"
              >
                <ExternalLink className="h-3.5 w-3.5" />
              </a>
            </div>
          );
        },
      }),
    ],
    [onSelectJobForDetail, onUpdateStatus]
  );

  const table = useReactTable({
    data: filteredData,
    columns,
    state: {
      sorting,
    },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getFilteredRowModel: getFilteredRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: {
      pagination: {
        pageSize: 15,
      },
    },
  });

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-6">
      
      {/* Page Title */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-black text-white tracking-tight">
            Explorador General de Posiciones
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Tabla densa con filtros multidimensionales sobre las {jobs.length} vacantes analizadas.
          </p>
        </div>
      </div>

      {/* Multifaceted Filter Bar */}
      <div className="p-4 rounded-xl border border-slate-800 bg-slate-900/60 backdrop-blur-md space-y-4">
        
        {/* Top Filter Row: Search & Slider */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          
          {/* Free Text Search */}
          <div className="relative md:col-span-2">
            <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={globalSearch}
              onChange={(e) => setGlobalSearch(e.target.value)}
              placeholder="Buscar por rol, empresa, tecnología (C++, ROS2, LangGraph, Kalman, PyTorch)..."
              className="w-full pl-9 pr-4 py-2 bg-slate-950 border border-slate-800 rounded-lg text-xs text-slate-100 focus:outline-none focus:border-cyan-500 transition-colors"
            />
          </div>

          {/* Min Score Slider */}
          <div className="flex items-center gap-3 bg-slate-950 border border-slate-800 px-3.5 py-2 rounded-lg">
            <SlidersHorizontal className="h-4 w-4 text-slate-400 shrink-0" />
            <div className="flex-1 space-y-1">
              <div className="flex justify-between text-[11px] font-medium text-slate-400">
                <span>Score Mínimo</span>
                <span className="font-mono text-cyan-400 font-bold">{minScore}%</span>
              </div>
              <input
                type="range"
                min="0"
                max="90"
                step="5"
                value={minScore}
                onChange={(e) => setMinScore(Number(e.target.value))}
                className="w-full accent-cyan-400 cursor-pointer h-1.5"
              />
            </div>
          </div>
        </div>

        {/* Dropdown Filters Row */}
        <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-800/80 text-xs">
          {/* Domain Filter */}
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Dominio:</span>
            <select
              value={domainFilter}
              onChange={(e) => setDomainFilter(e.target.value)}
              className="bg-slate-950 border border-slate-800 text-slate-200 rounded px-2.5 py-1 focus:outline-none focus:border-cyan-500 cursor-pointer"
            >
              <option value="All">Todos los dominios</option>
              <option value="Physical AI">Physical AI</option>
              <option value="Mobile Robotics">Mobile Robotics</option>
              <option value="Control & Automation">Control & Automation</option>
              <option value="Agentic AI">Agentic AI</option>
              <option value="Embedded/Mechatronics">Embedded/Mechatronics</option>
            </select>
          </div>

          {/* Tier Filter */}
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Empresa:</span>
            <select
              value={tierFilter}
              onChange={(e) => setTierFilter(e.target.value)}
              className="bg-slate-950 border border-slate-800 text-slate-200 rounded px-2.5 py-1 focus:outline-none focus:border-cyan-500 cursor-pointer"
            >
              <option value="All">Todos los tiers</option>
              <option value="Big Tech">Big Tech</option>
              <option value="High-Growth Startup">High-Growth Startup</option>
              <option value="Industrial Leader">Industrial Leader</option>
            </select>
          </div>

          {/* Modality Filter */}
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Modalidad:</span>
            <select
              value={locationTypeFilter}
              onChange={(e) => setLocationTypeFilter(e.target.value)}
              className="bg-slate-950 border border-slate-800 text-slate-200 rounded px-2.5 py-1 focus:outline-none focus:border-cyan-500 cursor-pointer"
            >
              <option value="All">Todas</option>
              <option value="Remote">Remoto</option>
              <option value="Hybrid">Híbrido</option>
              <option value="Onsite">Presencial</option>
            </select>
          </div>

          {/* Status Filter */}
          <div className="flex items-center gap-1.5">
            <span className="text-slate-400">Estado:</span>
            <select
              value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)}
              className="bg-slate-950 border border-slate-800 text-slate-200 rounded px-2.5 py-1 focus:outline-none focus:border-cyan-500 cursor-pointer"
            >
              <option value="All">Todos los estados</option>
              <option value="new">Nueva</option>
              <option value="saved">Guardada</option>
              <option value="applied">Aplicada</option>
              <option value="interviewing">Entrevista</option>
              <option value="rejected">Descartada</option>
            </select>
          </div>

          {(minScore > 0 || domainFilter !== "All" || tierFilter !== "All" || locationTypeFilter !== "All" || statusFilter !== "All" || globalSearch) && (
            <button
              onClick={() => {
                setMinScore(0);
                setDomainFilter("All");
                setTierFilter("All");
                setLocationTypeFilter("All");
                setStatusFilter("All");
                setGlobalSearch("");
              }}
              className="text-cyan-400 hover:text-cyan-300 text-xs font-semibold underline ml-auto"
            >
              Limpiar filtros
            </button>
          )}
        </div>

      </div>

      {/* Table Container */}
      <div className="rounded-xl border border-slate-800 bg-slate-900/40 backdrop-blur-md overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950/80 border-b border-slate-800 text-slate-400 uppercase tracking-wider font-mono text-[10px]">
              {table.getHeaderGroups().map((headerGroup) => (
                <tr key={headerGroup.id}>
                  {headerGroup.headers.map((header) => (
                    <th key={header.id} className="px-4 py-3.5 font-bold">
                      {header.isPlaceholder
                        ? null
                        : flexRender(header.column.columnDef.header, header.getContext())}
                    </th>
                  ))}
                </tr>
              ))}
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {table.getRowModel().rows.length === 0 ? (
                <tr>
                  <td colSpan={columns.length} className="px-4 py-12 text-center text-slate-500">
                    No se encontraron vacantes con los filtros seleccionados.
                  </td>
                </tr>
              ) : (
                table.getRowModel().rows.map((row) => (
                  <tr
                    key={row.id}
                    className="hover:bg-slate-800/30 transition-colors"
                  >
                    {row.getVisibleCells().map((cell) => (
                      <td key={cell.id} className="px-4 py-3 align-middle">
                        {flexRender(cell.column.columnDef.cell, cell.getContext())}
                      </td>
                    ))}
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>

        {/* Pagination Bar */}
        <div className="flex items-center justify-between px-4 py-3 border-t border-slate-800 bg-slate-950/60 text-xs text-slate-400">
          <div>
            Mostrando <span className="text-white font-mono">{table.getRowModel().rows.length}</span> de{" "}
            <span className="text-white font-mono">{filteredData.length}</span> posiciones
          </div>
          <div className="flex items-center gap-2">
            <button
              onClick={() => table.previousPage()}
              disabled={!table.getCanPreviousPage()}
              className="p-1.5 rounded-lg border border-slate-800 hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <span className="text-slate-300 font-mono">
              Página {table.getState().pagination.pageIndex + 1} de {Math.max(1, table.getPageCount())}
            </span>
            <button
              onClick={() => table.nextPage()}
              disabled={!table.getCanNextPage()}
              className="p-1.5 rounded-lg border border-slate-800 hover:bg-slate-800 disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>

      </div>

    </div>
  );
};

