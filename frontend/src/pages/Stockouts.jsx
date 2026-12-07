import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  RefreshCw,
  Package,
  ShieldCheck,
  Clock,
  Sparkles,
  Info,
} from "lucide-react";
import {
  ResponsiveContainer,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Cell,
  Legend,
} from "recharts";

import api from "../services/api";
import PageHeader from "../components/ui/PageHeader";
import KpiCard from "../components/ui/KpiCard";
import StatusBadge from "../components/ui/StatusBadge";
import FilterBar from "../components/ui/FilterBar";
import DataTable from "../components/ui/DataTable";
import AiExplainDrawer from "../components/ui/AiExplainDrawer";
import { ErrorBanner, PageSkeleton } from "../components/ui/Feedback";
import { ChartSvgDefs } from "../components/charts/ChartPrimitives";
import { resolveToneKey, useChartTheme } from "../components/charts/chartTheme";
import {
  exportToCsv,
  extractRecords,
  formatDate,
  formatNumber,
  getField,
} from "../utils/formatters";

const RISK_COLORS = {
  CRITICAL: "#dc2626",
  WARNING: "#f59e0b",
  SAFE: "#10b981",
  NO_DEMAND: "#94a3b8",
};

function getRisk(record) {
  return String(
    record.risk_level ?? record.risk ?? record.status ?? "UNKNOWN"
  )
    .trim()
    .toUpperCase();
}

function getDays(record) {
  const val =
    record.days_of_stock ??
    record.days_remaining ??
    record.days_until_stockout ??
    null;
  return val === null || val === undefined ? null : Number(val);
}

function StockoutChartTooltip({ active, payload }) {
  if (!active || !payload || payload.length === 0) return null;
  const row = payload[0]?.payload;
  return (
    <div className="mr-tooltip rounded-xl px-3.5 py-2.5 text-xs">
      <p className="font-bold text-slate-900 dark:text-white">{row?.fullName || row?.name}</p>
      {row?.facility && (
        <p className="mt-0.5 text-slate-500 dark:text-slate-400">{row.facility}</p>
      )}
      <div className="mt-1.5 space-y-1">
        {payload.map((entry) => (
          <div key={entry.dataKey} className="flex items-center gap-2">
            <span
              className="h-2 w-2 rounded-full"
              style={{ backgroundColor: entry.color || row?.color || "#2563eb" }}
            />
            <span className="text-slate-600 dark:text-slate-300">{entry.name}:</span>
            <span className="num-tabular font-bold text-slate-900 dark:text-white">
              {formatNumber(entry.value)}
              {row?.unit || ""}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function Stockouts() {
  const chartTheme = useChartTheme();
  const [records, setRecords] = useState([]);
  const [riskSummary, setRiskSummary] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState("ALL");
  const [facilityFilter, setFacilityFilter] = useState("ALL");
  const [selectedRecord, setSelectedRecord] = useState(null);

  const loadStockouts = useCallback(async () => {
    const response = await api.get("/api/stockouts/");
    return {
      rows: extractRecords(response.data, ["stockouts", "predictions"]),
      summary: response.data?.risk_summary || null,
    };
  }, []);

  useEffect(() => {
    let active = true;

    loadStockouts()
      .then(({ rows, summary }) => {
        if (!active) return;
        setRecords(rows);
        setRiskSummary(summary);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err.response?.data?.detail ||
            "Unable to load stockout intelligence. Please try again."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadStockouts]);

  const handleRefresh = async () => {
    try {
      setRefreshing(true);
      setError("");
      const { rows, summary } = await loadStockouts();
      setRecords(rows);
      setRiskSummary(summary);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load stockout intelligence. Please try again."
      );
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  };

  const counts = useMemo(() => {
    if (riskSummary) {
      return {
        critical: Number(riskSummary.critical || 0),
        warning: Number(riskSummary.warning || 0),
        safe: Number(riskSummary.safe || 0),
        noDemand: Number(riskSummary.no_demand || 0),
      };
    }

    return {
      critical: records.filter((r) => getRisk(r) === "CRITICAL").length,
      warning: records.filter((r) => getRisk(r) === "WARNING").length,
      safe: records.filter((r) => getRisk(r) === "SAFE").length,
      noDemand: records.filter((r) => getRisk(r) === "NO_DEMAND").length,
    };
  }, [records, riskSummary]);

  const facilities = useMemo(() => {
    const names = records
      .map((r) => getField(r, ["facility_name", "facility_id"], ""))
      .filter(Boolean);
    return [...new Set(names)].sort((a, b) => a.localeCompare(b));
  }, [records]);

  const filteredRecords = useMemo(() => {
    const query = search.trim().toLowerCase();

    return records.filter((item) => {
      const risk = getRisk(item);
      const facility = getField(item, ["facility_name", "facility_id"], "");

      if (riskFilter !== "ALL" && risk !== riskFilter) return false;
      if (facilityFilter !== "ALL" && facility !== facilityFilter) return false;

      if (!query) return true;

      return [
        item.medicine_name,
        item.medicine_id,
        item.facility_name,
        item.facility_id,
        item.risk_level,
      ]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(query));
    });
  }, [records, search, riskFilter, facilityFilter]);

  // Top 10 lowest days_of_stock items (for active demand records)
  const urgentHorizonChartData = useMemo(() => {
    return filteredRecords
      .filter((item) => {
        const d = getDays(item);
        return d !== null && Number.isFinite(d) && getRisk(item) !== "NO_DEMAND";
      })
      .sort((a, b) => getDays(a) - getDays(b))
      .slice(0, 10)
      .map((item) => {
        const med = getField(item, ["medicine_name", "medicine_id"], "Unknown");
        const fac = getField(item, ["facility_name", "facility_id"], "");
        const risk = getRisk(item);
        return {
          name: med.length > 18 ? `${med.slice(0, 17)}…` : med,
          fullName: med,
          facility: fac,
          days: Number(getDays(item).toFixed(1)),
          color: RISK_COLORS[risk] || "#2563eb",
          unit: " days",
        };
      });
  }, [filteredRecords]);

  // Facility breakdown of Critical vs Warning
  const facilityHotspotData = useMemo(() => {
    const grouped = new Map();

    records.forEach((item) => {
      const fac = getField(item, ["facility_name", "facility_id"], "Unknown");
      if (!grouped.has(fac)) {
        grouped.set(fac, {
          name: fac.length > 16 ? `${fac.slice(0, 15)}…` : fac,
          fullName: fac,
          critical: 0,
          warning: 0,
          safe: 0,
        });
      }
      const bucket = grouped.get(fac);
      const risk = getRisk(item);
      if (risk === "CRITICAL") bucket.critical += 1;
      else if (risk === "WARNING") bucket.warning += 1;
      else if (risk === "SAFE") bucket.safe += 1;
    });

    return Array.from(grouped.values())
      .sort((a, b) => b.critical * 2 + b.warning - (a.critical * 2 + a.warning))
      .slice(0, 8);
  }, [records]);

  const columns = useMemo(
    () => [
      {
        key: "medicine_name",
        label: "Medicine",
        sortable: true,
        sortValue: (r) => getField(r, ["medicine_name", "medicine_id"], ""),
        render: (r) => (
          <div>
            <p className="font-semibold text-slate-900 dark:text-white">
              {getField(r, ["medicine_name", "medicine_id"])}
            </p>
            {r.medicine_id && r.medicine_name && (
              <p className="text-[11px] text-slate-400">{r.medicine_id}</p>
            )}
          </div>
        ),
      },
      {
        key: "facility_name",
        label: "Facility",
        sortable: true,
        sortValue: (r) => getField(r, ["facility_name", "facility_id"], ""),
        render: (r) => (
          <span className="text-slate-700 dark:text-slate-300">
            {getField(r, ["facility_name", "facility_id"])}
          </span>
        ),
      },
      {
        key: "available_stock",
        label: "Available Stock",
        sortable: true,
        align: "right",
        sortValue: (r) => Number(r.available_stock ?? r.current_stock ?? 0),
        render: (r) => (
          <span className="num-tabular font-semibold text-slate-800 dark:text-slate-200">
            {formatNumber(r.available_stock ?? r.current_stock)}
          </span>
        ),
      },
      {
        key: "average_daily_demand",
        label: "Daily Demand",
        sortable: true,
        align: "right",
        sortValue: (r) =>
          Number(r.average_daily_demand ?? r.daily_demand ?? 0),
        render: (r) => (
          <span className="num-tabular text-slate-600 dark:text-slate-300">
            {formatNumber(r.average_daily_demand ?? r.daily_demand)}
          </span>
        ),
      },
      {
        key: "days_of_stock",
        label: "Coverage",
        sortable: true,
        sortValue: (r) => getDays(r) ?? 999999,
        render: (r) => {
          const days = getDays(r);
          if (days === null) {
            return <span className="text-xs text-slate-400">No demand</span>;
          }
          const risk = getRisk(r);
          const pct = Math.min(100, Math.max(6, Math.round((days / 30) * 100)));
          const barColor =
            risk === "CRITICAL"
              ? "bg-red-500"
              : risk === "WARNING"
                ? "bg-amber-500"
                : "bg-emerald-500";

          return (
            <div className="min-w-[115px]">
              <div className="flex items-center justify-between text-xs">
                <span className="num-tabular font-semibold text-slate-800 dark:text-slate-200">
                  {formatNumber(days)} d
                </span>
              </div>
              <div className="mt-1 h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-700/60">
                <div
                  className={`h-full rounded-full ${barColor}`}
                  style={{ width: `${pct}%` }}
                />
              </div>
            </div>
          );
        },
      },
      {
        key: "predicted_stockout_date",
        label: "Predicted Date",
        sortable: true,
        sortValue: (r) => r.predicted_stockout_date || r.predicted_date || "",
        render: (r) => (
          <span className="num-tabular text-xs text-slate-600 dark:text-slate-300">
            {formatDate(r.predicted_stockout_date ?? r.predicted_date)}
          </span>
        ),
      },
      {
        key: "risk_level",
        label: "Risk Level",
        sortable: true,
        sortValue: (r) => getRisk(r),
        render: (r) => <StatusBadge status={getRisk(r)} />,
      },
      {
        key: "actions",
        label: "AI Insight",
        align: "right",
        render: (r) => (
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setSelectedRecord(r);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg border border-blue-200 bg-blue-50/70 px-2.5 py-1.5 text-xs font-semibold text-blue-700 transition hover:bg-blue-100 dark:border-blue-400/30 dark:bg-blue-500/15 dark:text-cyan-300 dark:hover:bg-blue-500/25"
          >
            <Sparkles size={13} />
            <span>Explain</span>
          </button>
        ),
      },
    ],
    []
  );

  const handleExport = () => {
    exportToCsv(
      "mediraksha-stockouts.csv",
      [
        { label: "Medicine", exportValue: (r) => r.medicine_name ?? r.medicine_id },
        { label: "Facility", exportValue: (r) => r.facility_name ?? r.facility_id },
        { label: "Available Stock", exportValue: (r) => r.available_stock ?? r.current_stock ?? 0 },
        { label: "Daily Demand", exportValue: (r) => r.average_daily_demand ?? r.daily_demand ?? 0 },
        { label: "Days of Stock", exportValue: (r) => getDays(r) ?? "" },
        { label: "Predicted Stockout Date", exportValue: (r) => r.predicted_stockout_date ?? "" },
        { label: "Risk Level", exportValue: (r) => getRisk(r) },
      ],
      filteredRecords
    );
  };

  const explainPayload = useMemo(() => {
    if (!selectedRecord) return null;
    return {
      category: "stockout",
      facility_id: selectedRecord.facility_id || undefined,
      medicine_id: selectedRecord.medicine_id || undefined,
    };
  }, [selectedRecord]);

  if (loading) {
    return <PageSkeleton cards={4} rows={7} />;
  }

  if (error && records.length === 0) {
    return (
      <ErrorBanner
        title="Unable to Load Stockout Intelligence"
        message={error}
        onRetry={handleRefresh}
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Stockout Intelligence"
        subtitle="Monitor predictive stock depletion horizons and prioritize shortage mitigation across facilities."
        actions={
          <button
            type="button"
            onClick={handleRefresh}
            disabled={refreshing}
            className="mr-btn-secondary inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold disabled:opacity-60"
          >
            <RefreshCw
              size={15}
              className={refreshing ? "animate-spin" : ""}
            />
            <span>{refreshing ? "Refreshing..." : "Refresh"}</span>
          </button>
        }
      />

      {error && (
        <ErrorBanner
          title="Refresh Warning"
          message={error}
          onRetry={handleRefresh}
        />
      )}

      {/* Interactive KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Total Monitored"
          value={records.length}
          subtitle="Active facility-medicine pairs"
          icon={Package}
          tone="blue"
          active={riskFilter === "ALL"}
          onClick={() => setRiskFilter("ALL")}
        />
        <KpiCard
          title="Critical Stockouts"
          value={counts.critical}
          subtitle="Less than 7 days remaining"
          icon={AlertTriangle}
          tone="red"
          active={riskFilter === "CRITICAL"}
          onClick={() =>
            setRiskFilter((prev) => (prev === "CRITICAL" ? "ALL" : "CRITICAL"))
          }
        />
        <KpiCard
          title="Warning Stock"
          value={counts.warning}
          subtitle="7 to 14 days remaining"
          icon={Clock}
          tone="amber"
          active={riskFilter === "WARNING"}
          onClick={() =>
            setRiskFilter((prev) => (prev === "WARNING" ? "ALL" : "WARNING"))
          }
        />
        <KpiCard
          title="Safe Inventory"
          value={counts.safe}
          subtitle="More than 14 days coverage"
          icon={ShieldCheck}
          tone="emerald"
          active={riskFilter === "SAFE"}
          onClick={() =>
            setRiskFilter((prev) => (prev === "SAFE" ? "ALL" : "SAFE"))
          }
        />
      </div>

      {/* Analytics Charts */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Shortest Coverage Horizons (Top 10)
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Medicines with the fewest days of stock remaining in the current view
            </p>
          </div>

          {urgentHorizonChartData.length > 0 ? (
            <div className="h-[270px] w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
                <BarChart
                  data={urgentHorizonChartData}
                  layout="vertical"
                  margin={{ top: 4, right: 24, left: 10, bottom: 4 }}
                >
                  <ChartSvgDefs prefix="so-top" />
                  <CartesianGrid
                    strokeDasharray="3 3"
                    horizontal={false}
                    stroke={chartTheme.gridColor}
                  />
                  <XAxis
                    type="number"
                    tick={{ fontSize: 11, fill: chartTheme.tickColor }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    type="category"
                    dataKey="name"
                    width={125}
                    tick={{
                      fontSize: 11,
                      fill: chartTheme.strongTickColor,
                      fontWeight: 500,
                    }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    content={<StockoutChartTooltip />}
                    cursor={{ fill: chartTheme.cursorFill }}
                  />
                  <Bar
                    dataKey="days"
                    name="Coverage"
                    radius={[0, 8, 8, 0]}
                    maxBarSize={22}
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                    style={{ filter: "url(#so-top-bar-shadow)" }}
                  >
                    {urgentHorizonChartData.map((entry, idx) => (
                      <Cell
                        key={`${entry.fullName}-${idx}`}
                        fill={`url(#so-top-h-${resolveToneKey(entry.color)})`}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-[270px] items-center justify-center rounded-xl border border-dashed border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-xs text-slate-400">
              No active demand coverage records in this filter.
            </div>
          )}
        </div>

        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Facility Stockout Risk Exposure
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Critical vs Warning medicine alerts across healthcare facilities
            </p>
          </div>

          {facilityHotspotData.length > 0 ? (
            <div className="h-[270px] w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
                <BarChart
                  data={facilityHotspotData}
                  margin={{ top: 8, right: 16, left: 0, bottom: 24 }}
                >
                  <ChartSvgDefs prefix="so-fac" />
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke={chartTheme.gridColor}
                  />
                  <XAxis
                    dataKey="name"
                    tick={{ fontSize: 10, fill: chartTheme.strongTickColor }}
                    interval={0}
                    angle={-15}
                    textAnchor="end"
                    height={46}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    allowDecimals={false}
                    tick={{ fontSize: 11, fill: chartTheme.tickColor }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    content={<StockoutChartTooltip />}
                    cursor={{ fill: chartTheme.cursorFill }}
                  />
                  <Legend
                    wrapperStyle={{
                      fontSize: "12px",
                      color: chartTheme.strongTickColor,
                    }}
                  />
                  <Bar
                    dataKey="critical"
                    name="Critical"
                    stackId="risk"
                    fill="url(#so-fac-v-red)"
                    radius={[0, 0, 0, 0]}
                    maxBarSize={40}
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                  />
                  <Bar
                    dataKey="warning"
                    name="Warning"
                    stackId="risk"
                    fill="url(#so-fac-v-amber)"
                    radius={[8, 8, 0, 0]}
                    maxBarSize={40}
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-[270px] items-center justify-center rounded-xl border border-dashed border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-xs text-slate-400">
              No facility breakdown data available.
            </div>
          )}
        </div>
      </div>

      {/* Filters */}
      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search medicine, code, or facility..."
        pills={[
          { label: "All", value: "ALL", count: records.length },
          { label: "Critical", value: "CRITICAL", count: counts.critical },
          { label: "Warning", value: "WARNING", count: counts.warning },
          { label: "Safe", value: "SAFE", count: counts.safe },
          { label: "No Demand", value: "NO_DEMAND", count: counts.noDemand },
        ]}
        activePill={riskFilter}
        onPillChange={setRiskFilter}
        selects={
          facilities.length > 1
            ? [
                {
                  label: "Filter by facility",
                  value: facilityFilter,
                  onChange: setFacilityFilter,
                  options: [
                    { label: "All Facilities", value: "ALL" },
                    ...facilities.map((f) => ({ label: f, value: f })),
                  ],
                },
              ]
            : []
        }
        onExport={handleExport}
        exportDisabled={filteredRecords.length === 0}
      />

      {/* Table */}
      <DataTable
        title="Medicine Stockout Predictions"
        subtitle={`${formatNumber(filteredRecords.length, 0)} matching records · Click a row or Explain for AI insights`}
        columns={columns}
        data={filteredRecords}
        rowKey={(r, i) =>
          `${r.facility_id || "f"}-${r.medicine_id || "m"}-${i}`
        }
        onRowClick={(row) => setSelectedRecord(row)}
        minWidth="min-w-[960px]"
      />

      {/* Rules Callout */}
      <div className="flex items-start gap-3 rounded-2xl border border-blue-200/80 bg-blue-50/70 p-4 dark:border-blue-400/25 dark:bg-blue-500/10">
        <Info size={18} className="mt-0.5 shrink-0 text-blue-600 dark:text-cyan-400" />
        <div className="text-xs leading-relaxed text-blue-900 dark:text-blue-100">
          <span className="font-bold">Configured Risk Thresholds:</span>{" "}
          <strong>Critical</strong> (&lt; 7 days of stock),{" "}
          <strong>Warning</strong> (7–14 days), and <strong>Safe</strong> (&gt;
          14 days) based on current inventory and rolling daily demand.
        </div>
      </div>

      {/* AI Explanation Drawer */}
      <AiExplainDrawer
        open={Boolean(selectedRecord)}
        onClose={() => setSelectedRecord(null)}
        title={
          selectedRecord
            ? getField(selectedRecord, ["medicine_name", "medicine_id"])
            : ""
        }
        subtitle={
          selectedRecord
            ? getField(selectedRecord, ["facility_name", "facility_id"])
            : ""
        }
        badge={
          selectedRecord && <StatusBadge status={getRisk(selectedRecord)} />
        }
        explainPayload={explainPayload}
        details={
          selectedRecord
            ? [
                {
                  label: "Available Stock",
                  value: formatNumber(
                    selectedRecord.available_stock ??
                      selectedRecord.current_stock
                  ),
                },
                {
                  label: "Avg Daily Demand",
                  value: formatNumber(
                    selectedRecord.average_daily_demand ??
                      selectedRecord.daily_demand
                  ),
                },
                {
                  label: "Days Remaining",
                  value:
                    getDays(selectedRecord) === null
                      ? "No demand"
                      : `${formatNumber(getDays(selectedRecord))} days`,
                },
                {
                  label: "Predicted Stockout",
                  value: formatDate(
                    selectedRecord.predicted_stockout_date ??
                      selectedRecord.predicted_date
                  ),
                },
              ]
            : []
        }
      />
    </div>
  );
}
