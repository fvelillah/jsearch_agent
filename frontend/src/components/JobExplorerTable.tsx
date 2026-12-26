import React, { useMemo, useState } from "react";
import {
  createColumnHelper,
  flexRender,
  getCoreRowModel,
  getPaginationRowModel,
  getSortedRowModel,
  SortingState,
  useReactTable,
} from "@tanstack/react-table";
import {
  Building2,
  ExternalLink,
  Search,
  ArrowUpDown,
  ChevronLeft,
  ChevronRight,
  Eye,
  SlidersHorizontal,
  Globe,
  MapPin,
} from "lucide-react";
import { Job } from "../types";

const COUNTRY_FLAGS: Record<string, string> = {
  Germany: "🇩🇪",
  Italy: "🇮🇹",
  Switzerland: "🇨🇭",
  UK: "🇬🇧",
  France: "🇫🇷",
  Spain: "🇪🇸",
  Netherlands: "🇳🇱",
  Norway: "🇳🇴",
  Sweden: "🇸🇪",
  Denmark: "🇩🇰",
  Austria: "🇦🇹",
  Belgium: "🇧🇪",
  Finland: "🇫🇮",
  Ireland: "🇮🇪",
  Poland: "🇵🇱",
  Portugal: "🇵🇹",
  Greece: "🇬🇷",
  Czechia: "🇨🇿",
  USA: "🇺🇸",
  Canada: "🇨🇦",
  Japan: "🇯🇵",
  Singapore: "🇸🇬",
  "Europe (General)": "🇪🇺",
};

const CONTINENT_LABELS: Record<string, string> = {
  Europe: "🇪🇺 Europa",
  "North America": "🌎 Norteamérica",
  Asia: "🌏 Asia",
  "South America": "🌎 Sudamérica",
  Oceania: "🌏 Oceanía",
  "Global / Remote": "🌐 Global / Remoto",
};

function extractCountry(job: Job): string {
  const cr = (job.country_region || "").trim();
  if (cr) {
    // Strip city in parentheses: "Germany (Munich)" -> "Germany"
    const base = cr.split("(")[0].trim();
    if (base.toLowerCase() === "europe" || base.toLowerCase() === "eu") {
      return "Europe (General)";
    }
    if (base) return base;
  }
  const loc = (job.location || "").toLowerCase();
  if (loc.includes("germany") || loc.includes("munich") || loc.includes("berlin") || loc.includes("stuttgart")) return "Germany";
  if (loc.includes("italy") || loc.includes("turin") || loc.includes("torino") || loc.includes("milan")) return "Italy";
  if (loc.includes("switzerland") || loc.includes("zurich") || loc.includes("lausanne")) return "Switzerland";
  if (loc.includes("united kingdom") || loc.includes("london") || loc.includes("oxford") || loc.includes("cambridge")) return "UK";
  if (loc.includes("france") || loc.includes("paris")) return "France";
  if (loc.includes("spain") || loc.includes("madrid") || loc.includes("barcelona")) return "Spain";
  if (loc.includes("netherlands") || loc.includes("amsterdam") || loc.includes("delft")) return "Netherlands";
  if (loc.includes("norway") || loc.includes("oslo") || loc.includes("moss")) return "Norway";
  if (loc.includes("sweden") || loc.includes("stockholm")) return "Sweden";
  if (loc.includes("usa") || loc.includes("united states") || loc.includes("california")) return "USA";
  if (loc.includes("canada") || loc.includes("toronto")) return "Canada";
  return job.is_europe ? "Europe (General)" : "Otro / Global";
}

function extractContinent(job: Job): string {
  if (job.is_europe) return "Europe";
  const text = `${job.country_region || ""} ${job.location || ""}`.toLowerCase();
  if (
    ["usa", "united states", "canada", "mexico", "california", "new york", "texas", "boston", "seattle", "pittsburgh", "san francisco", "mountain view", "palo alto"].some(
      (k) => text.includes(k)
    )
  ) {
    return "North America";
  }
  if (["japan", "tokyo", "china", "singapore", "korea", "india", "israel", "uae", "dubai", "taiwan"].some((k) => text.includes(k))) {
    return "Asia";
  }
  if (["colombia", "brazil", "argentina", "chile", "peru"].some((k) => text.includes(k))) {
    return "South America";
  }
  if (["australia", "new zealand", "sydney", "melbourne"].some((k) => text.includes(k))) {
    return "Oceania";
  }
  return "Global / Remote";
}

interface JobExplorerTableProps {
  jobs: Job[];
  onSelectJobForDetail: (job: Job) => void;
  onUpdateStatus: (jobId: number, status: string) => Promise<void>;
}

export const JobExplorerTable: React.FC<JobExplorerTableProps> = ({
  jobs,
  onSelectJobForDetail,
  onUpdateStatus,
}) => {
  const [globalSearch, setGlobalSearch] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [continentFilter, setContinentFilter] = useState("Europe");
  const [countryFilter, setCountryFilter] = useState("All");
  const [internshipsOnly, setInternshipsOnly] = useState(false);
  const [domainFilter, setDomainFilter] = useState("All");
  const [tierFilter, setTierFilter] = useState("All");
  const [locationTypeFilter, setLocationTypeFilter] = useState("All");
  const [statusFilter, setStatusFilter] = useState("All");
  const [sorting, setSorting] = useState<SortingState>([{ id: "score", desc: true }]);

  // Dynamic continent counts
  const continentOptions = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const j of jobs) {
      const c = extractContinent(j);
      counts[c] = (counts[c] || 0) + 1;
    }
    const order = ["Europe", "North America", "Asia", "South America", "Oceania", "Global / Remote"];
    return order.map((c) => ({ key: c, label: CONTINENT_LABELS[c] || c, count: counts[c] || 0 }));
  }, [jobs]);

  // Dynamic country list scoped to selected continent
  const countryOptions = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const j of jobs) {
      if (continentFilter !== "All" && extractContinent(j) !== continentFilter) continue;
      const country = extractCountry(j);
      counts[country] = (counts[country] || 0) + 1;
    }
    return Object.entries(counts)
      .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0]))
      .map(([country, count]) => ({
        country,
        count,
        flag: COUNTRY_FLAGS[country] || "📍",
      }));
  }, [jobs, continentFilter]);

  const handleContinentChange = (nextContinent: string) => {
    setContinentFilter(nextContinent);
    setCountryFilter("All");
  };

  const filteredData = useMemo(() => {
    return jobs.filter((job) => {
      const score = job.evaluation?.match_score || 0;
      if (score < minScore) return false;
      if (continentFilter !== "All" && extractContinent(job) !== continentFilter) return false;
      if (countryFilter !== "All" && extractCountry(job) !== countryFilter) return false;
      if (internshipsOnly && !job.is_internship) return false;
      if (domainFilter !== "All" && job.domain_category !== domainFilter) return false;
      if (tierFilter !== "All" && job.company_tier !== tierFilter) return false;
      if (locationTypeFilter !== "All" && job.location_type !== locationTypeFilter) return false;
      if (statusFilter !== "All" && job.status !== statusFilter) return false;

      if (globalSearch.trim()) {
        const q = globalSearch.toLowerCase();
        const skills = (job.evaluation?.matched_skills || []).join(" ").toLowerCase();
        const hay = `${job.title} ${job.company} ${job.location} ${job.country_region} ${job.description} ${skills}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [jobs, minScore, continentFilter, countryFilter, internshipsOnly, domainFilter, tierFilter, locationTypeFilter, statusFilter, globalSearch]);

  const columnHelper = createColumnHelper<Job>();

  const columns = useMemo(
    () => [
      columnHelper.accessor((row) => row.evaluation?.match_score || 0, {
        id: "score",
        header: ({ column }) => (
          <button
            onClick={() => column.toggleSorting(column.getIsSorted() === "asc")}
            className="flex items-center gap-1 font-bold hover:text-white"
          >
            Score
            <ArrowUpDown className="h-3 w-3" />
          </button>
        ),
        cell: (info) => {
          const score = info.getValue();
          const style =
            score >= 80
              ? "text-emerald-300 bg-emerald-500/10 border-emerald-500/30"
              : score >= 65
              ? "text-amber-300 bg-amber-500/10 border-amber-500/30"
              : "text-slate-400 bg-slate-800/50 border-slate-700";
          return (
            <span className={`inline-flex font-mono font-black text-xs px-2.5 py-1 rounded-lg border ${style}`}>
              {score}%
            </span>
          );
        },
      }),
      columnHelper.accessor("title", {
        header: "Posición & Empresa",
        cell: (info) => {
          const job = info.row.original;
          return (
            <div className="space-y-0.5 max-w-md">
              <div
                onClick={() => onSelectJobForDetail(job)}
                className="font-bold text-white hover:text-cyan-300 transition-colors cursor-pointer text-xs sm:text-sm line-clamp-1"
              >
                {job.title}
              </div>
              <div className="flex flex-wrap items-center gap-1.5 text-[11px] text-slate-400">
                <span className="flex items-center gap-1 font-medium text-slate-300">
                  <Building2 className="h-3 w-3 text-slate-500" />
                  {job.company}
                </span>
                <span className="px-1.5 rounded bg-slate-800 text-[10px] text-slate-300">{job.company_tier}</span>
                {job.is_internship && (
                  <span className="px-1.5 rounded bg-sky-500/15 text-sky-300 border border-sky-500/30 text-[10px]">
                    🎓 Intern
                  </span>
                )}
              </div>
            </div>
          );
        },
      }),
      columnHelper.accessor("domain_category", {
        header: "Dominio",
        cell: (info) => (
          <span className="text-[11px] font-mono px-2 py-0.5 rounded bg-slate-900 border border-slate-800 text-slate-300 whitespace-nowrap">
            {info.getValue()}
          </span>
        ),
      }),
      columnHelper.accessor("location", {
        header: "Región & Ubicación",
        cell: (info) => {
          const job = info.row.original;
          return (
            <div className="text-xs space-y-0.5 max-w-[200px]">
              <div className="text-slate-200 flex items-center gap-1 truncate">
                <span>{job.is_europe ? "🇪🇺" : "🌍"}</span>
                <span className="truncate">{job.location}</span>
              </div>
              <div className="text-[10px] text-slate-500 font-mono flex items-center gap-1.5">
                <span>{job.location_type}</span>
                <span>·</span>
                <span>{job.source}</span>
              </div>
            </div>
          );
        },
      }),
      columnHelper.accessor("status", {
        header: "Estado",
        cell: (info) => {
          const job = info.row.original;
          const colors: Record<string, string> = {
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
              className={`text-[11px] font-mono px-2 py-1 rounded-lg border focus:outline-none cursor-pointer ${
                colors[job.status] || colors.new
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
      columnHelper.display({
        id: "actions",
        header: "Ver",
        cell: (info) => {
          const job = info.row.original;
          return (
            <div className="flex items-center gap-1.5">
              <button
                onClick={() => onSelectJobForDetail(job)}
                title="Detalle y Adaptar CV"
                className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white"
              >
                <Eye className="h-3.5 w-3.5" />
              </button>
              <a
                href={job.url}
                target="_blank"
                rel="noopener noreferrer"
                title="Oferta original"
                className="p-1.5 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 hover:text-white"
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
    state: { sorting },
    onSortingChange: setSorting,
    getCoreRowModel: getCoreRowModel(),
    getSortedRowModel: getSortedRowModel(),
    getPaginationRowModel: getPaginationRowModel(),
    initialState: { pagination: { pageSize: 15 } },
  });

  return (
    <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 py-7 space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-2xl font-black text-white tracking-tight">Explorador de Posiciones</h1>
          <p className="text-xs text-slate-400 mt-0.5">
            Filtra por región europea, internships, match score, dominio y stack técnico.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={() => handleContinentChange(continentFilter === "Europe" ? "All" : "Europe")}
            className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition-all ${
              continentFilter === "Europe"
                ? "bg-cyan-500/20 text-cyan-200 border-cyan-500/50"
                : "bg-slate-900 text-slate-400 border-slate-800"
            }`}
          >
            🇪🇺 Solo Europa
          </button>
          <button
            onClick={() => setInternshipsOnly(!internshipsOnly)}
            className={`px-3 py-1.5 rounded-xl text-xs font-bold border transition-all ${
              internshipsOnly
                ? "bg-sky-500/20 text-sky-200 border-sky-500/50"
                : "bg-slate-900 text-slate-400 border-slate-800"
            }`}
          >
            🎓 Solo Internships
          </button>
        </div>
      </div>

      {/* Filters Panel */}
      <div className="p-4 rounded-2xl border border-slate-800 bg-slate-900/60 space-y-4">
        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div className="relative md:col-span-2">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={globalSearch}
              onChange={(e) => setGlobalSearch(e.target.value)}
              placeholder="Buscar por empresa, ciudad (Zurich, Munich, London, Turin) o skill (ROS2, C++, PyTorch)..."
              className="w-full pl-9 pr-4 py-2 bg-slate-950 border border-slate-800 rounded-xl text-xs text-slate-100 focus:outline-none focus:border-cyan-500"
            />
          </div>
          <div className="flex items-center gap-3 bg-slate-950 border border-slate-800 px-3.5 py-2 rounded-xl">
            <SlidersHorizontal className="h-4 w-4 text-slate-400 shrink-0" />
            <div className="flex-1">
              <div className="flex justify-between text-[11px] text-slate-400">
                <span>Match mínimo</span>
                <span className="font-mono font-bold text-cyan-400">{minScore}%</span>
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

        <div className="flex flex-wrap items-center gap-2.5 pt-2 border-t border-slate-800/80 text-xs">
          {/* Geographic Filter: Continent */}
          <div className="flex items-center gap-1.5 bg-slate-950 border border-cyan-500/30 rounded-lg px-2 py-1">
            <Globe className="h-3.5 w-3.5 text-cyan-400 shrink-0" />
            <select
              value={continentFilter}
              onChange={(e) => handleContinentChange(e.target.value)}
              aria-label="Filtrar por continente"
              className="bg-slate-950 text-slate-100 font-medium focus:outline-none cursor-pointer pr-1"
            >
              <option value="All">Continente: Todos ({jobs.length})</option>
              {continentOptions.map((c) => (
                <option key={c.key} value={c.key}>
                  {c.label} ({c.count})
                </option>
              ))}
            </select>
          </div>

          {/* Geographic Filter: Country */}
          <div className="flex items-center gap-1.5 bg-slate-950 border border-cyan-500/30 rounded-lg px-2 py-1">
            <MapPin className="h-3.5 w-3.5 text-cyan-400 shrink-0" />
            <select
              value={countryFilter}
              onChange={(e) => setCountryFilter(e.target.value)}
              aria-label="Filtrar por país"
              className="bg-slate-950 text-slate-100 font-medium focus:outline-none cursor-pointer pr-1"
            >
              <option value="All">País: Todos ({countryOptions.reduce((acc, o) => acc + o.count, 0)})</option>
              {countryOptions.map((o) => (
                <option key={o.country} value={o.country}>
                  {o.flag} {o.country} ({o.count})
                </option>
              ))}
            </select>
          </div>

          <select
            value={domainFilter}
            onChange={(e) => setDomainFilter(e.target.value)}
            className="bg-slate-950 border border-slate-800 text-slate-200 rounded-lg px-2.5 py-1.5"
          >
            <option value="All">Dominio: Todos</option>
            <option value="Physical AI">Physical AI</option>
            <option value="Mobile Robotics">Mobile Robotics</option>
            <option value="Control & Automation">Control & Automation</option>
            <option value="Agentic AI">Agentic AI</option>
            <option value="Embedded/Mechatronics">Embedded/Mechatronics</option>
          </select>

          <select
            value={tierFilter}
            onChange={(e) => setTierFilter(e.target.value)}
            className="bg-slate-950 border border-slate-800 text-slate-200 rounded-lg px-2.5 py-1.5"
          >
            <option value="All">Empresa: Todos</option>
            <option value="High-Growth Startup">High-Growth Startup</option>
            <option value="Big Tech">Big Tech</option>
            <option value="Industrial Leader">Industrial Leader</option>
            <option value="Research Lab">Research Lab</option>
          </select>

          <select
            value={locationTypeFilter}
            onChange={(e) => setLocationTypeFilter(e.target.value)}
            className="bg-slate-950 border border-slate-800 text-slate-200 rounded-lg px-2.5 py-1.5"
          >
            <option value="All">Modalidad: Todas</option>
            <option value="Remote">Remoto</option>
            <option value="Hybrid">Híbrido</option>
            <option value="Onsite">Presencial</option>
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="bg-slate-950 border border-slate-800 text-slate-200 rounded-lg px-2.5 py-1.5"
          >
            <option value="All">Estado: Todos</option>
            <option value="new">Nueva</option>
            <option value="saved">Guardada</option>
            <option value="applied">Aplicada</option>
            <option value="interviewing">Entrevista</option>
            <option value="rejected">Descartada</option>
          </select>

          <button
            onClick={() => {
              setMinScore(0);
              setContinentFilter("All");
              setCountryFilter("All");
              setInternshipsOnly(false);
              setDomainFilter("All");
              setTierFilter("All");
              setLocationTypeFilter("All");
              setStatusFilter("All");
              setGlobalSearch("");
            }}
            className="text-cyan-400 hover:text-cyan-300 font-semibold ml-auto"
          >
            Reiniciar filtros
          </button>
        </div>
      </div>

      {/* Table */}
      <div className="rounded-2xl border border-slate-800 bg-slate-900/40 overflow-hidden">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="bg-slate-950/90 border-b border-slate-800 text-slate-400 uppercase tracking-wider font-mono text-[10px]">
              {table.getHeaderGroups().map((hg) => (
                <tr key={hg.id}>
                  {hg.headers.map((h) => (
                    <th key={h.id} className="px-4 py-3.5 font-bold">
                      {h.isPlaceholder ? null : flexRender(h.column.columnDef.header, h.getContext())}
                    </th>
                  ))}
                </tr>
              ))}
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {table.getRowModel().rows.length === 0 ? (
                <tr>
                  <td colSpan={columns.length} className="px-4 py-12 text-center text-slate-500">
                    Sin resultados con los filtros seleccionados.
                  </td>
                </tr>
              ) : (
                table.getRowModel().rows.map((row) => (
                  <tr key={row.id} className="hover:bg-slate-800/30 transition-colors">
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

        <div className="flex items-center justify-between px-4 py-3 border-t border-slate-800 bg-slate-950/60 text-xs text-slate-400">
          <span>
            Mostrando <strong className="text-white font-mono">{table.getRowModel().rows.length}</strong> de{" "}
            <strong className="text-white font-mono">{filteredData.length}</strong>
          </span>
          <div className="flex items-center gap-2">
            <button
              onClick={() => table.previousPage()}
              disabled={!table.getCanPreviousPage()}
              className="p-1.5 rounded-lg border border-slate-800 hover:bg-slate-800 disabled:opacity-40"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <span className="font-mono text-slate-300">
              {table.getState().pagination.pageIndex + 1} / {Math.max(1, table.getPageCount())}
            </span>
            <button
              onClick={() => table.nextPage()}
              disabled={!table.getCanNextPage()}
              className="p-1.5 rounded-lg border border-slate-800 hover:bg-slate-800 disabled:opacity-40"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
    </div>
  );
};
