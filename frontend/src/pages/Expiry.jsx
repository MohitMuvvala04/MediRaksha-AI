import { useCallback, useEffect, useMemo, useState } from "react";
import {
  AlertTriangle,
  RefreshCw,
  Package,
  CalendarClock,
  TrendingDown,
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
} from "recharts";

import api from "../services/api";
import PageHeader from "../components/ui/PageHeader";
import KpiCard from "../components/ui/KpiCard";
import StatusBadge from "../components/ui/StatusBadge";
import FilterBar from "../components/ui/FilterBar";
import DataTable from "../components/ui/DataTable";
import AiExplainDrawer from "../components/ui/AiExplainDrawer";
import { ErrorBanner, PageSkeleton } from "../components/ui/Feedback";
import {
  ChartSvgDefs,
  EnterpriseDonutChart,
} from "../components/charts/ChartPrimitives";
import { resolveToneKey, useChartTheme } from "../components/charts/chartTheme";
import {
  exportToCsv,
  extractRecords,
  formatDate,
  formatNumber,
  getField,
} from "../utils/formatters";

const EXPIRY_COLORS = {
  HIGH: "#dc2626",
  MEDIUM: "#f59e0b",
  LOW: "#10b981",
};

function getRisk(item) {
  return String(
    item.expiry_risk ?? item.risk_level ?? item.risk ?? "UNKNOWN"
  )
    .trim()
    .toUpperCase();
}

function getBatchQuantity(item) {
  return Number(
    item.current_quantity ??
      item.available_quantity ??
      item.quantity ??
      item.current_stock ??
      0
  );
}

function getPredictedWaste(item) {
  return Number(
    item.predicted_expiry_waste ??
      item.predicted_waste ??
      item.at_risk_quantity ??
      0
  );
}

function ExpiryChartTooltip({ active, payload }) {
  if (!active || !payload || payload.length === 0) return null;
  const row = payload[0]?.payload;

  return (
    <div className="mr-tooltip rounded-xl px-3.5 py-2.5 text-xs">
      <p className="font-bold text-slate-900 dark:text-white">{row?.fullName || row?.name}</p>
      {row?.subtitle && (
        <p className="mt-0.5 text-slate-500 dark:text-slate-400">{row.subtitle}</p>
      )}
      <div className="mt-1.5 flex items-center gap-2">
        <span
          className="h-2.5 w-2.5 rounded-full"
          style={{ backgroundColor: row?.color || "#2563eb" }}
        />
        <span className="text-slate-600 dark:text-slate-300">Predicted Waste:</span>
        <span className="num-tabular font-bold text-slate-900 dark:text-white">
          {formatNumber(payload[0].value)} units
        </span>
      </div>
    </div>
  );
}

export default function Expiry() {
  const chartTheme = useChartTheme();
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [riskFilter, setRiskFilter] = useState("ALL");
  const [facilityFilter, setFacilityFilter] = useState("ALL");
  const [selectedRecord, setSelectedRecord] = useState(null);

  const loadExpiry = useCallback(async () => {
    const response = await api.get("/api/expiry/");
    return extractRecords(response.data, ["batches", "expiry_records"]);
  }, []);

  useEffect(() => {
    let active = true;

    loadExpiry()
      .then((rows) => {
        if (!active) return;
        setRecords(rows);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err.response?.data?.detail || "Unable to load expiry intelligence."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadExpiry]);

  const handleRefresh = async () => {
    try {
      setRefreshing(true);
      setError("");
      const rows = await loadExpiry();
      setRecords(rows);
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to load expiry intelligence."
      );
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  };

  const counts = useMemo(() => {
    const high = records.filter((r) => getRisk(r) === "HIGH").length;
    const medium = records.filter((r) => getRisk(r) === "MEDIUM").length;
    const low = records.filter((r) => getRisk(r) === "LOW").length;
    const totalWaste = records.reduce(
      (sum, item) => sum + getPredictedWaste(item),
      0
    );

    return { high, medium, low, totalWaste };
  }, [records]);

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
        item.batch_id,
        item.batch_number,
        item.recommendation,
      ]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(query));
    });
  }, [records, search, riskFilter, facilityFilter]);

  const expiryRiskDonutData = useMemo(
    () =>
      [
        {
          name: "High Risk",
          value: counts.high,
          color: EXPIRY_COLORS.HIGH,
          tone: "red",
        },
        {
          name: "Medium Risk",
          value: counts.medium,
          color: EXPIRY_COLORS.MEDIUM,
          tone: "amber",
        },
        {
          name: "Low Risk",
          value: counts.low,
          color: EXPIRY_COLORS.LOW,
          tone: "emerald",
        },
      ].filter((item) => item.value > 0),
    [counts]
  );

  const topWasteBatchesChart = useMemo(() => {
    return [...filteredRecords]
      .filter((r) => getPredictedWaste(r) > 0)
      .sort((a, b) => getPredictedWaste(b) - getPredictedWaste(a))
      .slice(0, 8)
      .map((item) => {
        const med = getField(item, ["medicine_name", "medicine_id"], "Unknown");
        const batch = getField(item, ["batch_id", "batch_number"], "");
        const fac = getField(item, ["facility_name", "facility_id"], "");
        const risk = getRisk(item);
        return {
          name: med.length > 17 ? `${med.slice(0, 16)}…` : med,
          fullName: `${med} (${batch})`,
          subtitle: fac,
          waste: Number(getPredictedWaste(item).toFixed(2)),
          color: EXPIRY_COLORS[risk] || "#2563eb",
        };
      });
  }, [filteredRecords]);

  const wasteByFacilityChart = useMemo(() => {
    const grouped = new Map();

    records.forEach((item) => {
      const fac = getField(item, ["facility_name", "facility_id"], "Unknown");
      const current = grouped.get(fac) || {
        name: fac.length > 16 ? `${fac.slice(0, 15)}…` : fac,
        fullName: fac,
        waste: 0,
        batches: 0,
      };
      current.waste += getPredictedWaste(item);
      current.batches += 1;
      grouped.set(fac, current);
    });

    return Array.from(grouped.values())
      .map((entry) => ({
        ...entry,
        waste: Number(entry.waste.toFixed(1)),
        subtitle: `${entry.batches} monitored batches`,
        color: "#0f2744",
      }))
      .sort((a, b) => b.waste - a.waste)
      .slice(0, 8);
  }, [records]);

  const columns = useMemo(
    () => [
      {
        key: "medicine_name",
        label: "Medicine & Batch",
        sortable: true,
        sortValue: (r) => getField(r, ["medicine_name", "medicine_id"], ""),
        render: (r) => (
          <div>
            <p className="font-semibold text-slate-900 dark:text-white">
              {getField(r, ["medicine_name", "medicine_id"])}
            </p>
            <p className="num-tabular text-[11px] text-slate-400">
              Batch: {getField(r, ["batch_id", "batch_number"])}
            </p>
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
        key: "current_quantity",
        label: "Available Qty",
        sortable: true,
        align: "right",
        sortValue: (r) => getBatchQuantity(r),
        render: (r) => (
          <span className="num-tabular font-semibold text-slate-800 dark:text-slate-200">
            {formatNumber(getBatchQuantity(r))}
          </span>
        ),
      },
      {
        key: "daily_demand",
        label: "Daily Demand",
        sortable: true,
        align: "right",
        sortValue: (r) => Number(r.daily_demand ?? 0),
        render: (r) => (
          <span className="num-tabular text-slate-600 dark:text-slate-300">
            {formatNumber(r.daily_demand)}
          </span>
        ),
      },
      {
        key: "days_to_expiry",
        label: "Expiry Window",
        sortable: true,
        sortValue: (r) => Number(r.days_to_expiry ?? 99999),
        render: (r) => {
          const days =
            r.days_to_expiry !== null && r.days_to_expiry !== undefined
              ? Number(r.days_to_expiry)
              : null;

          return (
            <div>
              <p className="num-tabular text-xs font-semibold text-slate-800 dark:text-slate-200">
                {days === null
                  ? "—"
                  : days <= 0
                    ? "Expired"
                    : `${formatNumber(days, 0)} days`}
              </p>
              <p className="num-tabular text-[11px] text-slate-400">
                {formatDate(r.expiry_date)}
              </p>
            </div>
          );
        },
      },
      {
        key: "predicted_expiry_waste",
        label: "Predicted Waste",
        sortable: true,
        align: "right",
        sortValue: (r) => getPredictedWaste(r),
        render: (r) => {
          const waste = getPredictedWaste(r);
          return (
            <span
              className={`num-tabular font-bold ${
                waste > 0
                  ? "text-red-700 dark:text-red-400"
                  : "text-slate-500 dark:text-slate-400"
              }`}
            >
              {formatNumber(waste)}
            </span>
          );
        },
      },
      {
        key: "expiry_risk",
        label: "Risk",
        sortable: true,
        sortValue: (r) => getRisk(r),
        render: (r) => <StatusBadge status={getRisk(r)} />,
      },
      {
        key: "recommendation",
        label: "Recommendation",
        render: (r) => (
          <span className="inline-block max-w-[190px] truncate rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-700 dark:bg-[#112748] dark:text-slate-300" title={r.recommendation || ""}>
            {r.recommendation || "Monitor"}
          </span>
        ),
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
      "mediraksha-expiry-intelligence.csv",
      [
        { label: "Medicine", exportValue: (r) => r.medicine_name ?? r.medicine_id },
        { label: "Batch ID", exportValue: (r) => r.batch_id ?? r.batch_number },
        { label: "Facility", exportValue: (r) => r.facility_name ?? r.facility_id },
        { label: "Current Quantity", exportValue: (r) => getBatchQuantity(r) },
        { label: "Daily Demand", exportValue: (r) => r.daily_demand ?? 0 },
        { label: "Expiry Date", exportValue: (r) => r.expiry_date ?? "" },
        { label: "Days To Expiry", exportValue: (r) => r.days_to_expiry ?? "" },
        { label: "Predicted Waste", exportValue: (r) => getPredictedWaste(r) },
        { label: "Expiry Risk", exportValue: (r) => getRisk(r) },
        { label: "Recommendation", exportValue: (r) => r.recommendation ?? "" },
      ],
      filteredRecords
    );
  };

  const explainPayload = useMemo(() => {
    if (!selectedRecord) return null;
    return {
      category: "expiry",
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
        title="Unable to Load Expiry Intelligence"
        message={error}
        onRetry={handleRefresh}
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Expiry Management"
        subtitle="Track batch shelf-life exposure, predicted expiry waste, and FEFO/redistribution actions."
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

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Total Batches"
          value={records.length}
          subtitle="Monitored medicine batches"
          icon={Package}
          tone="blue"
          active={riskFilter === "ALL"}
          onClick={() => setRiskFilter("ALL")}
        />
        <KpiCard
          title="High Expiry Risk"
          value={counts.high}
          subtitle="Immediate transfer or FEFO action"
          icon={AlertTriangle}
          tone="red"
          active={riskFilter === "HIGH"}
          onClick={() =>
            setRiskFilter((prev) => (prev === "HIGH" ? "ALL" : "HIGH"))
          }
        />
        <KpiCard
          title="Medium Expiry Risk"
          value={counts.medium}
          subtitle="Monitor consumption velocity"
          icon={CalendarClock}
          tone="amber"
          active={riskFilter === "MEDIUM"}
          onClick={() =>
            setRiskFilter((prev) => (prev === "MEDIUM" ? "ALL" : "MEDIUM"))
          }
        />
        <KpiCard
          title="Predicted Waste"
          value={counts.totalWaste}
          subtitle="Estimated units at expiry risk"
          suffix="units"
          icon={TrendingDown}
          tone="navy"
        />
      </div>

      {/* Analytics Charts */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Expiry Risk Distribution
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Share of monitored batches across expiry risk tiers
            </p>
          </div>

          <EnterpriseDonutChart
            data={expiryRiskDonutData}
            total={records.length}
            centerLabel="Total Batches"
            unitLabel="Batches"
            height={230}
          />
        </div>

        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Top Batches by Predicted Waste
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Batches with the highest projected unused units before expiration
            </p>
          </div>

          {topWasteBatchesChart.length > 0 ? (
            <div className="h-[290px] w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
                <BarChart
                  data={topWasteBatchesChart}
                  layout="vertical"
                  margin={{ top: 4, right: 24, left: 10, bottom: 4 }}
                >
                  <ChartSvgDefs prefix="exp-top" />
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
                    content={<ExpiryChartTooltip />}
                    cursor={{ fill: chartTheme.cursorFill }}
                  />
                  <Bar
                    dataKey="waste"
                    name="Predicted Waste"
                    radius={[0, 8, 8, 0]}
                    maxBarSize={22}
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                    style={{ filter: "url(#exp-top-bar-shadow)" }}
                  >
                    {topWasteBatchesChart.map((entry, idx) => (
                      <Cell
                        key={`${entry.fullName}-${idx}`}
                        fill={`url(#exp-top-h-${resolveToneKey(entry.color)})`}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-[290px] items-center justify-center rounded-xl border border-dashed border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-xs text-slate-400">
              No predicted expiry waste in the current view.
            </div>
          )}
        </div>
      </div>

      <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
        <div className="mb-4">
          <h2 className="text-base font-bold text-slate-900 dark:text-white">
            Predicted Expiry Waste by Facility
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Aggregate at-risk units across healthcare facilities
          </p>
        </div>

        {wasteByFacilityChart.length > 0 ? (
          <div className="h-[250px] w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
              <BarChart
                data={wasteByFacilityChart}
                margin={{ top: 10, right: 20, left: 0, bottom: 24 }}
              >
                <ChartSvgDefs prefix="exp-fac" />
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
                  tick={{ fontSize: 11, fill: chartTheme.tickColor }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  content={<ExpiryChartTooltip />}
                  cursor={{ fill: chartTheme.cursorFill }}
                />
                <Bar
                  dataKey="waste"
                  name="Predicted Waste"
                  fill="url(#exp-fac-v-blue)"
                  radius={[8, 8, 0, 0]}
                  maxBarSize={46}
                  isAnimationActive={!chartTheme.reducedMotion}
                  animationDuration={chartTheme.animDuration}
                  style={{ filter: "url(#exp-fac-bar-shadow)" }}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        ) : (
          <div className="flex h-[250px] items-center justify-center rounded-xl border border-dashed border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-xs text-slate-400">
            No facility waste distribution available.
          </div>
        )}
      </div>

      {/* Filters */}
      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search medicine, batch ID, facility, or recommendation..."
        pills={[
          { label: "All Batches", value: "ALL", count: records.length },
          { label: "High Risk", value: "HIGH", count: counts.high },
          { label: "Medium Risk", value: "MEDIUM", count: counts.medium },
          { label: "Low Risk", value: "LOW", count: counts.low },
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

      {/* DataTable */}
      <DataTable
        title="Medicine Batch Expiry Analysis"
        subtitle={`${formatNumber(filteredRecords.length, 0)} batches displayed · Click any row or Explain for AI insights`}
        columns={columns}
        data={filteredRecords}
        rowKey={(r, i) =>
          `${r.batch_id || r.batch_number || "b"}-${r.facility_id || "f"}-${i}`
        }
        onRowClick={(row) => setSelectedRecord(row)}
        minWidth="min-w-[1060px]"
      />

      {/* Callout */}
      <div className="flex items-start gap-3 rounded-2xl border border-amber-200/80 bg-amber-50/70 p-4 dark:border-amber-400/25 dark:bg-amber-500/10">
        <Info size={18} className="mt-0.5 shrink-0 text-amber-600 dark:text-amber-300" />
        <div className="text-xs leading-relaxed text-amber-900 dark:text-amber-100">
          <span className="font-bold">Expiry Risk Guidance:</span> Prioritize
          high-risk batches for First-Expired, First-Out (FEFO) dispensing or
          inter-facility redistribution before shelf life expires, subject to
          cold-chain and clinical safety requirements.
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
            ? `${getField(selectedRecord, ["facility_name", "facility_id"])} · Batch ${getField(selectedRecord, ["batch_id", "batch_number"])}`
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
                  label: "Current Quantity",
                  value: formatNumber(getBatchQuantity(selectedRecord)),
                },
                {
                  label: "Daily Demand",
                  value: formatNumber(selectedRecord.daily_demand),
                },
                {
                  label: "Days to Expiry",
                  value:
                    selectedRecord.days_to_expiry != null
                      ? `${formatNumber(selectedRecord.days_to_expiry, 0)} days`
                      : "—",
                },
                {
                  label: "Predicted Waste",
                  value: `${formatNumber(getPredictedWaste(selectedRecord))} units`,
                },
                {
                  label: "Expiry Date",
                  value: formatDate(selectedRecord.expiry_date),
                },
                {
                  label: "Recommendation",
                  value: selectedRecord.recommendation || "Monitor",
                },
              ]
            : []
        }
      />
    </div>
  );
}
