import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Activity,
  Brain,
  TrendingUp,
  RefreshCw,
  Building2,
  Award,
  Calendar,
  Info,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  Cell,
} from "recharts";

import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import PageHeader from "../components/ui/PageHeader";
import KpiCard from "../components/ui/KpiCard";
import StatusBadge from "../components/ui/StatusBadge";
import FilterBar from "../components/ui/FilterBar";
import DataTable from "../components/ui/DataTable";
import { ErrorBanner, PageSkeleton } from "../components/ui/Feedback";
import { ChartSvgDefs } from "../components/charts/ChartPrimitives";
import { resolveToneKey, useChartTheme } from "../components/charts/chartTheme";
import {
  exportToCsv,
  extractRecords,
  formatDate,
  formatNumber,
} from "../utils/formatters";

const MODEL_COLORS = {
  LIGHTGBM: "#2563eb",
  HOLT_WINTERS: "#0f2744",
  MOVING_AVERAGE: "#0284c7",
};

function formatModelName(name) {
  if (!name) return "—";
  return String(name)
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

function ForecastChartTooltip({ active, payload }) {
  if (!active || !payload || payload.length === 0) return null;
  const row = payload[0]?.payload;

  return (
    <div className="mr-tooltip rounded-xl px-3.5 py-2.5 text-xs">
      <p className="font-bold text-slate-900 dark:text-white">
        {row?.fullDate || row?.day || row?.name}
      </p>
      {row?.model && (
        <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
          Model: {formatModelName(row.model)}
          {row?.horizonDay ? ` · Day +${row.horizonDay}` : ""}
        </p>
      )}
      <div className="mt-1.5 space-y-1">
        {payload.map((entry) => (
          <div key={entry.dataKey} className="flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: entry.color || "#2563eb" }}
            />
            <span className="text-slate-600 dark:text-slate-300">{entry.name}:</span>
            <span className="num-tabular font-bold text-slate-900 dark:text-white">
              {formatNumber(entry.value)}
            </span>
          </div>
        ))}
      </div>
    </div>
  );
}

export default function Forecasting() {
  const { user } = useAuth();
  const chartTheme = useChartTheme();

  const [facilities, setFacilities] = useState([]);
  const [medicines, setMedicines] = useState([]);
  const [forecasts, setForecasts] = useState([]);
  const [selectedPairForecasts, setSelectedPairForecasts] = useState([]);
  const [modelComparison, setModelComparison] = useState([]);
  const [summaryData, setSummaryData] = useState(null);

  const [selectedFacility, setSelectedFacility] = useState("");
  const [selectedMedicine, setSelectedMedicine] = useState("");
  const [search, setSearch] = useState("");
  const [modelFilter, setModelFilter] = useState("ALL");

  const [loading, setLoading] = useState(true);
  const [pairLoading, setPairLoading] = useState(false);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");

  const loadInitialData = useCallback(async () => {
    const forecastParams = { limit: 1000 };
    if (user?.role === "FACILITY_PHARMACIST" && user?.facility_id) {
      forecastParams.facility_id = user.facility_id;
    }

    const [
      forecastRes,
      comparisonRes,
      summaryRes,
      facilitiesRes,
      medicinesRes,
    ] = await Promise.all([
      api.get("/api/forecasts/", { params: forecastParams }),
      api.get("/api/forecasts/models/comparison"),
      api.get("/api/forecasts/summary"),
      api.get("/api/facilities").catch(() => ({ data: { facilities: [] } })),
      api.get("/api/medicines").catch(() => ({ data: { medicines: [] } })),
    ]);

    const forecastRows = extractRecords(forecastRes.data, ["forecasts"]);
    const comparisonRows = extractRecords(comparisonRes.data, [
      "model_comparison",
      "models",
    ]);
    const facilityRows = facilitiesRes?.data?.facilities || [];
    const medicineRows = medicinesRes?.data?.medicines || [];

    return {
      forecastRows,
      comparisonRows,
      summary: summaryRes.data || null,
      facilityRows,
      medicineRows,
    };
  }, [user]);

  useEffect(() => {
    let active = true;

    loadInitialData()
      .then(
        ({
          forecastRows,
          comparisonRows,
          summary,
          facilityRows,
          medicineRows,
        }) => {
          if (!active) return;

          setForecasts(forecastRows);
          setModelComparison(comparisonRows);
          setSummaryData(summary);
          setFacilities(facilityRows);
          setMedicines(medicineRows);

          const defaultFac =
            user?.role === "FACILITY_PHARMACIST" && user?.facility_id
              ? user.facility_id
              : forecastRows[0]?.facility_id || facilityRows[0]?.id || "";
          const defaultMed =
            forecastRows.find((f) => f.facility_id === defaultFac)
              ?.medicine_id ||
            forecastRows[0]?.medicine_id ||
            medicineRows[0]?.id ||
            "";

          setSelectedFacility((prev) => prev || defaultFac);
          setSelectedMedicine((prev) => prev || defaultMed);
          setError("");
        }
      )
      .catch((err) => {
        if (!active) return;
        setError(
          err.response?.data?.detail ||
            "Unable to load forecasting data. Please try again."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadInitialData, user?.role, user?.facility_id]);

  // Fetch coherent 30-day forecast series whenever facility + medicine selection changes
  useEffect(() => {
    if (!selectedFacility || !selectedMedicine) return;
    let active = true;

    const fetchPair = async () => {
      setPairLoading(true);
      try {
        const res = await api.get("/api/forecasts/", {
          params: {
            facility_id: selectedFacility,
            medicine_id: selectedMedicine,
            limit: 100,
          },
        });
        if (!active) return;
        setSelectedPairForecasts(extractRecords(res.data, ["forecasts"]));
      } catch {
        if (!active) return;
        setSelectedPairForecasts([]);
      } finally {
        if (active) setPairLoading(false);
      }
    };

    fetchPair();

    return () => {
      active = false;
    };
  }, [selectedFacility, selectedMedicine]);

  const handleRefresh = async () => {
    try {
      setRefreshing(true);
      setError("");
      const {
        forecastRows,
        comparisonRows,
        summary,
        facilityRows,
        medicineRows,
      } = await loadInitialData();

      setForecasts(forecastRows);
      setModelComparison(comparisonRows);
      setSummaryData(summary);
      setFacilities(facilityRows);
      setMedicines(medicineRows);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load forecasting data. Please try again."
      );
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  };

  // Lookup maps from /api/facilities and /api/medicines
  const facilityMap = useMemo(() => {
    const map = new Map();
    facilities.forEach((f) => map.set(f.id, f.name));
    return map;
  }, [facilities]);

  const medicineMap = useMemo(() => {
    const map = new Map();
    medicines.forEach((m) => map.set(m.id, m.name));
    return map;
  }, [medicines]);

  const resolveFacilityName = useCallback(
    (itemOrId) => {
      const id =
        typeof itemOrId === "string"
          ? itemOrId
          : itemOrId?.facility_id ?? itemOrId?.facility;
      const explicitName =
        typeof itemOrId === "object" ? itemOrId?.facility_name : null;
      return explicitName || facilityMap.get(id) || id || "—";
    },
    [facilityMap]
  );

  const resolveMedicineName = useCallback(
    (itemOrId) => {
      const id =
        typeof itemOrId === "string"
          ? itemOrId
          : itemOrId?.medicine_id ?? itemOrId?.medicine;
      const explicitName =
        typeof itemOrId === "object" ? itemOrId?.medicine_name : null;
      return explicitName || medicineMap.get(id) || id || "—";
    },
    [medicineMap]
  );

  // Available facility options respecting FACILITY_PHARMACIST scope
  const facilityOptions = useMemo(() => {
    if (user?.role === "FACILITY_PHARMACIST" && user?.facility_id) {
      return [
        {
          id: user.facility_id,
          name: resolveFacilityName(user.facility_id),
        },
      ];
    }

    if (facilities.length > 0) {
      return facilities.map((f) => ({ id: f.id, name: f.name }));
    }

    const ids = Array.from(
      new Set(forecasts.map((f) => f.facility_id).filter(Boolean))
    );
    return ids.map((id) => ({ id, name: id }));
  }, [user, facilities, forecasts, resolveFacilityName]);

  const medicineOptions = useMemo(() => {
    if (medicines.length > 0) {
      return medicines.map((m) => ({ id: m.id, name: m.name }));
    }
    const ids = Array.from(
      new Set(forecasts.map((f) => f.medicine_id).filter(Boolean))
    );
    return ids.map((id) => ({ id, name: id }));
  }, [medicines, forecasts]);

  // Correct mapping to summary.forecast_summary
  const forecastSummary = summaryData?.forecast_summary || {};
  const horizonDays = summaryData?.forecast_horizon_days ?? 30;

  // Coherent 30-day time series for selected facility + medicine
  const seriesChartData = useMemo(() => {
    const sourceRows =
      selectedPairForecasts.length > 0
        ? selectedPairForecasts
        : forecasts.filter(
            (r) =>
              r.facility_id === selectedFacility &&
              r.medicine_id === selectedMedicine
          );

    return [...sourceRows]
      .sort((a, b) => {
        const ha = Number(a.forecast_horizon_day ?? 0);
        const hb = Number(b.forecast_horizon_day ?? 0);
        if (ha && hb) return ha - hb;
        return String(a.forecast_date || "").localeCompare(
          String(b.forecast_date || "")
        );
      })
      .map((item, idx) => ({
        day: item.forecast_date
          ? new Date(item.forecast_date).toLocaleDateString("en-IN", {
              day: "2-digit",
              month: "short",
            })
          : `Day ${idx + 1}`,
        fullDate: formatDate(item.forecast_date),
        predicted: Number(
          item.predicted_demand ??
            item.forecasted_demand ??
            item.predicted_quantity ??
            0
        ),
        model: item.model_used || item.model_name,
        horizonDay: item.forecast_horizon_day || idx + 1,
      }));
  }, [selectedPairForecasts, forecasts, selectedFacility, selectedMedicine]);

  const seriesStats = useMemo(() => {
    if (seriesChartData.length === 0) {
      return { total: 0, avg: 0, peak: 0, model: null };
    }
    const total = seriesChartData.reduce((s, r) => s + r.predicted, 0);
    const peak = Math.max(...seriesChartData.map((r) => r.predicted));
    return {
      total,
      avg: total / seriesChartData.length,
      peak,
      model: seriesChartData[0]?.model || null,
    };
  }, [seriesChartData]);

  // Pair-level model comparison for selected facility + medicine
  const pairModels = useMemo(() => {
    return modelComparison
      .filter(
        (m) =>
          m.facility_id === selectedFacility &&
          m.medicine_id === selectedMedicine
      )
      .sort((a, b) => Number(a.mae ?? 9999) - Number(b.mae ?? 9999));
  }, [modelComparison, selectedFacility, selectedMedicine]);

  // Aggregate model comparison across all pairs (MOVING_AVERAGE, HOLT_WINTERS, LIGHTGBM)
  const aggregateModelBenchmarks = useMemo(() => {
    const grouped = new Map();

    const scopedComparison =
      user?.role === "FACILITY_PHARMACIST" && user?.facility_id
        ? modelComparison.filter((m) => m.facility_id === user.facility_id)
        : modelComparison;

    scopedComparison.forEach((row) => {
      const name = String(row.model_name || row.model || "UNKNOWN").toUpperCase();
      if (!grouped.has(name)) {
        grouped.set(name, {
          model_name: name,
          label: formatModelName(name),
          count: 0,
          maeSum: 0,
          rmseSum: 0,
          mapeSum: 0,
          selectedWins: 0,
        });
      }
      const bucket = grouped.get(name);
      bucket.count += 1;
      bucket.maeSum += Number(row.mae ?? 0);
      bucket.rmseSum += Number(row.rmse ?? 0);
      bucket.mapeSum += Number(row.mape ?? 0);
      if (
        row.selected_model === true ||
        String(row.selected_model).toLowerCase() === "true"
      ) {
        bucket.selectedWins += 1;
      }
    });

    return Array.from(grouped.values()).map((b) => ({
      model_name: b.model_name,
      label: b.label,
      avgMae: b.count ? Number((b.maeSum / b.count).toFixed(2)) : 0,
      avgRmse: b.count ? Number((b.rmseSum / b.count).toFixed(2)) : 0,
      avgMape: b.count ? Number((b.mapeSum / b.count).toFixed(2)) : 0,
      selectedWins: b.selectedWins,
      color: MODEL_COLORS[b.model_name] || "#2563eb",
    }));
  }, [modelComparison, user]);

  // Available models for FilterBar pills
  const modelTypes = useMemo(() => {
    const set = new Set(
      forecasts.map((f) => String(f.model_used || f.model_name || "").toUpperCase()).filter(Boolean)
    );
    return Array.from(set).sort();
  }, [forecasts]);

  const filteredForecasts = useMemo(() => {
    const query = search.trim().toLowerCase();

    return forecasts.filter((item) => {
      const model = String(item.model_used || item.model_name || "").toUpperCase();
      if (modelFilter !== "ALL" && model !== modelFilter) return false;

      if (!query) return true;

      const facName = resolveFacilityName(item);
      const medName = resolveMedicineName(item);

      return [
        medName,
        item.medicine_id,
        facName,
        item.facility_id,
        model,
        item.forecast_date,
      ]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(query));
    });
  }, [
    forecasts,
    search,
    modelFilter,
    resolveFacilityName,
    resolveMedicineName,
  ]);

  const columns = useMemo(
    () => [
      {
        key: "medicine",
        label: "Medicine",
        sortable: true,
        sortValue: (r) => resolveMedicineName(r),
        render: (r) => (
          <div>
            <p className="font-semibold text-slate-900 dark:text-white">
              {resolveMedicineName(r)}
            </p>
            <p className="text-[11px] text-slate-400">{r.medicine_id || "—"}</p>
          </div>
        ),
      },
      {
        key: "facility",
        label: "Facility",
        sortable: true,
        sortValue: (r) => resolveFacilityName(r),
        render: (r) => (
          <div>
            <p className="text-slate-700 dark:text-slate-300">{resolveFacilityName(r)}</p>
            <p className="text-[11px] text-slate-400">{r.facility_id || "—"}</p>
          </div>
        ),
      },
      {
        key: "forecast_date",
        label: "Forecast Date",
        sortable: true,
        sortValue: (r) => r.forecast_date || "",
        render: (r) => (
          <span className="num-tabular text-xs font-medium text-slate-700 dark:text-slate-200">
            {formatDate(r.forecast_date)}
          </span>
        ),
      },
      {
        key: "forecast_horizon_day",
        label: "Horizon",
        sortable: true,
        align: "right",
        sortValue: (r) => Number(r.forecast_horizon_day ?? 0),
        render: (r) => (
          <span className="num-tabular text-xs text-slate-500 dark:text-slate-400">
            {r.forecast_horizon_day ? `Day +${r.forecast_horizon_day}` : "—"}
          </span>
        ),
      },
      {
        key: "predicted_demand",
        label: "Predicted Demand",
        sortable: true,
        align: "right",
        sortValue: (r) => Number(r.predicted_demand ?? 0),
        render: (r) => (
          <span className="num-tabular font-bold text-blue-700 dark:text-cyan-300">
            {formatNumber(r.predicted_demand)}
          </span>
        ),
      },
      {
        key: "model_used",
        label: "Selected Model",
        sortable: true,
        sortValue: (r) => r.model_used || r.model_name || "",
        render: (r) => {
          const model = String(r.model_used || r.model_name || "UNKNOWN").toUpperCase();
          return (
            <StatusBadge
              status="INFO"
              label={formatModelName(model)}
              dot={false}
            />
          );
        },
      },
    ],
    [resolveFacilityName, resolveMedicineName]
  );

  const handleExport = () => {
    exportToCsv(
      "mediraksha-demand-forecasts.csv",
      [
        { label: "Medicine", exportValue: (r) => resolveMedicineName(r) },
        { label: "Medicine ID", exportValue: (r) => r.medicine_id ?? "" },
        { label: "Facility", exportValue: (r) => resolveFacilityName(r) },
        { label: "Facility ID", exportValue: (r) => r.facility_id ?? "" },
        { label: "Forecast Date", exportValue: (r) => r.forecast_date ?? "" },
        {
          label: "Horizon Day",
          exportValue: (r) => r.forecast_horizon_day ?? "",
        },
        {
          label: "Predicted Demand",
          exportValue: (r) => r.predicted_demand ?? 0,
        },
        {
          label: "Model Used",
          exportValue: (r) => r.model_used ?? r.model_name ?? "",
        },
      ],
      filteredForecasts
    );
  };

  if (loading) {
    return <PageSkeleton cards={4} rows={7} />;
  }

  if (error && forecasts.length === 0) {
    return (
      <ErrorBanner
        title="Unable to Load Demand Forecasting"
        message={error}
        onRetry={handleRefresh}
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Demand Forecasting"
        subtitle="Explore 30-day medicine consumption projections and multi-model accuracy benchmarks."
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

      {/* Corrected KPI Cards mapped from summary.forecast_summary */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Total Forecasts"
          value={forecastSummary.total_forecasts ?? forecasts.length}
          subtitle="Stored demand projection rows"
          icon={Activity}
          tone="blue"
        />
        <KpiCard
          title="Forecast Horizon"
          value={horizonDays}
          suffix="days"
          subtitle="Forward consumption window"
          icon={Calendar}
          tone="navy"
        />
        <KpiCard
          title="Models Evaluated"
          value={
            forecastSummary.models_used ??
            (aggregateModelBenchmarks.length || "—")
          }
          subtitle="Moving Avg · Holt-Winters · LightGBM"
          icon={Brain}
          tone="emerald"
        />
        <KpiCard
          title="Facilities & Medicines"
          value={forecastSummary.facilities_covered ?? facilityOptions.length}
          subtitle={
            forecastSummary.medicines_covered != null
              ? `${formatNumber(
                  forecastSummary.medicines_covered,
                  0
                )} medicines modeled`
              : "Active forecast coverage"
          }
          icon={Building2}
          tone="amber"
        />
      </div>

      {/* Interactive 30-Day Pair Explorer & Model Comparison */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-3">
        {/* 30-Day Demand Projection Chart */}
        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6 xl:col-span-2">
          <div className="mb-5 flex flex-col gap-4 border-b border-[var(--mr-border)] pb-4 lg:flex-row lg:items-center lg:justify-between">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-bold text-slate-900 dark:text-white">
                  30-Day Demand Forecast Trajectory
                </h2>
                {seriesStats.model && (
                  <StatusBadge
                    status="INFO"
                    label={`Selected: ${formatModelName(seriesStats.model)}`}
                  />
                )}
              </div>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                {resolveMedicineName(selectedMedicine)} at{" "}
                {resolveFacilityName(selectedFacility)}
              </p>
            </div>

            {/* Facility & Medicine Selectors */}
            <div className="flex flex-wrap items-center gap-2.5">
              <select
                aria-label="Select facility"
                value={selectedFacility}
                onChange={(e) => setSelectedFacility(e.target.value)}
                disabled={
                  user?.role === "FACILITY_PHARMACIST" &&
                  facilityOptions.length <= 1
                }
                className="mr-input rounded-xl px-3 py-2 text-xs font-semibold disabled:opacity-70"
              >
                {facilityOptions.map((fac) => (
                  <option
                    key={fac.id}
                    value={fac.id}
                    className="bg-white text-slate-900 dark:bg-[#0d1f3a] dark:text-slate-100"
                  >
                    {fac.name} ({fac.id})
                  </option>
                ))}
              </select>

              <select
                aria-label="Select medicine"
                value={selectedMedicine}
                onChange={(e) => setSelectedMedicine(e.target.value)}
                className="mr-input rounded-xl px-3 py-2 text-xs font-semibold"
              >
                {medicineOptions.map((med) => (
                  <option
                    key={med.id}
                    value={med.id}
                    className="bg-white text-slate-900 dark:bg-[#0d1f3a] dark:text-slate-100"
                  >
                    {med.name} ({med.id})
                  </option>
                ))}
              </select>
            </div>
          </div>

          {/* Series Summary Strip */}
          {seriesChartData.length > 0 && (
            <div className="mb-4 grid grid-cols-3 gap-3">
              <div className="mr-card-subtle rounded-xl px-3.5 py-2.5">
                <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  30-Day Total
                </p>
                <p className="num-tabular mt-0.5 text-base font-bold text-slate-900 dark:text-white">
                  {formatNumber(seriesStats.total)} units
                </p>
              </div>
              <div className="mr-card-subtle rounded-xl px-3.5 py-2.5">
                <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  Daily Average
                </p>
                <p className="num-tabular mt-0.5 text-base font-bold text-blue-700 dark:text-cyan-300">
                  {formatNumber(seriesStats.avg)} / day
                </p>
              </div>
              <div className="mr-card-subtle rounded-xl px-3.5 py-2.5">
                <p className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                  Peak Day Demand
                </p>
                <p className="num-tabular mt-0.5 text-base font-bold text-slate-900 dark:text-white">
                  {formatNumber(seriesStats.peak)} units
                </p>
              </div>
            </div>
          )}

          {pairLoading ? (
            <div className="flex h-[260px] items-center justify-center rounded-xl border border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-xs text-slate-600 dark:text-slate-300">
              <RefreshCw
                size={16}
                className="mr-2 animate-spin text-blue-600 dark:text-cyan-400"
              />
              Loading forecast series...
            </div>
          ) : seriesChartData.length > 0 ? (
            <div className="h-[260px] w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
                <AreaChart
                  data={seriesChartData}
                  margin={{ top: 12, right: 16, left: 0, bottom: 4 }}
                >
                  <defs>
                    <linearGradient id="mrForecastGrad" x1="0" y1="0" x2="0" y2="1">
                      <stop
                        offset="5%"
                        stopColor={chartTheme.isDark ? "#22d3ee" : "#2563eb"}
                        stopOpacity={chartTheme.isDark ? 0.34 : 0.28}
                      />
                      <stop
                        offset="95%"
                        stopColor={chartTheme.isDark ? "#3b82f6" : "#2563eb"}
                        stopOpacity={0.02}
                      />
                    </linearGradient>
                    <linearGradient id="mrForecastStroke" x1="0" y1="0" x2="1" y2="0">
                      <stop offset="0%" stopColor="#3b82f6" />
                      <stop
                        offset="100%"
                        stopColor={chartTheme.isDark ? "#22d3ee" : "#0284c7"}
                      />
                    </linearGradient>
                  </defs>
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke={chartTheme.gridColor}
                  />
                  <XAxis
                    dataKey="day"
                    tick={{ fontSize: 11, fill: chartTheme.tickColor }}
                    axisLine={false}
                    tickLine={false}
                    minTickGap={18}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: chartTheme.tickColor }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip content={<ForecastChartTooltip />} />
                  <Area
                    type="monotone"
                    dataKey="predicted"
                    name="Predicted Demand"
                    stroke="url(#mrForecastStroke)"
                    strokeWidth={2.75}
                    fill="url(#mrForecastGrad)"
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                    activeDot={{
                      r: 5,
                      fill: chartTheme.isDark ? "#22d3ee" : "#1d4ed8",
                      stroke: chartTheme.sliceStroke,
                      strokeWidth: 2,
                    }}
                  />
                </AreaChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-[260px] items-center justify-center rounded-xl border border-dashed border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] px-4 text-center text-xs text-slate-500 dark:text-slate-400">
              No forecast series found for the selected facility and medicine.
            </div>
          )}
        </div>

        {/* Pair-Specific Model Comparison */}
        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Model Benchmark (Selected Pair)
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Accuracy comparison across evaluated forecasting models
            </p>
          </div>

          {pairModels.length > 0 ? (
            <div className="space-y-3">
              {pairModels.map((model) => {
                const isSelected =
                  model.selected_model === true ||
                  String(model.selected_model).toLowerCase() === "true";

                return (
                  <div
                    key={model.model_name}
                    className={`rounded-xl border p-4 transition ${
                      isSelected
                        ? "border-blue-300 bg-blue-50/60 ring-1 ring-blue-200 dark:border-blue-400/40 dark:bg-blue-500/15 dark:ring-blue-400/25"
                        : "border-[var(--mr-border)] bg-[var(--mr-surface-subtle)]"
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-sm font-bold text-slate-900 dark:text-white">
                        {formatModelName(model.model_name)}
                      </span>
                      {isSelected && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-blue-600 px-2.5 py-0.5 text-[10px] font-bold text-white">
                          <Award size={11} />
                          Selected
                        </span>
                      )}
                    </div>

                    <div className="mt-3 grid grid-cols-3 gap-2 text-xs">
                      <div className="mr-card rounded-lg px-2.5 py-1.5">
                        <p className="text-[10px] text-slate-400">MAE</p>
                        <p className="num-tabular font-bold text-slate-800 dark:text-white">
                          {formatNumber(model.mae)}
                        </p>
                      </div>
                      <div className="mr-card rounded-lg px-2.5 py-1.5">
                        <p className="text-[10px] text-slate-400">RMSE</p>
                        <p className="num-tabular font-bold text-slate-800 dark:text-white">
                          {formatNumber(model.rmse)}
                        </p>
                      </div>
                      <div className="mr-card rounded-lg px-2.5 py-1.5">
                        <p className="text-[10px] text-slate-400">MAPE</p>
                        <p className="num-tabular font-bold text-slate-800 dark:text-white">
                          {model.mape != null
                            ? `${formatNumber(model.mape)}%`
                            : "—"}
                        </p>
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="flex h-[240px] items-center justify-center rounded-xl border border-dashed border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] px-4 text-center text-xs text-slate-500 dark:text-slate-400">
              No pair-level model metrics available for this combination.
            </div>
          )}
        </div>
      </div>

      {/* Aggregate Model Performance Analytics */}
      {aggregateModelBenchmarks.length > 0 && (
        <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
          <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
            <div className="mb-4">
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Average Error Metrics by Model
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Mean MAE and RMSE across all evaluated facility-medicine pairs
              </p>
            </div>

            <div className="h-[240px] w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
                <BarChart
                  data={aggregateModelBenchmarks}
                  margin={{ top: 12, right: 20, left: 0, bottom: 6 }}
                >
                  <ChartSvgDefs prefix="fc-err" />
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke={chartTheme.gridColor}
                  />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 12, fill: chartTheme.strongTickColor }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    tick={{ fontSize: 11, fill: chartTheme.tickColor }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip
                    content={<ForecastChartTooltip />}
                    cursor={{ fill: chartTheme.cursorFill }}
                  />
                  <Legend
                    wrapperStyle={{
                      fontSize: "12px",
                      color: chartTheme.strongTickColor,
                    }}
                  />
                  <Bar
                    dataKey="avgMae"
                    name="Avg MAE"
                    fill="url(#fc-err-v-blue)"
                    radius={[8, 8, 0, 0]}
                    maxBarSize={42}
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                    style={{ filter: "url(#fc-err-bar-shadow)" }}
                  />
                  <Bar
                    dataKey="avgRmse"
                    name="Avg RMSE"
                    fill="url(#fc-err-v-cyan)"
                    radius={[8, 8, 0, 0]}
                    maxBarSize={42}
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                    style={{ filter: "url(#fc-err-bar-shadow)" }}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>

          <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
            <div className="mb-4">
              <h2 className="text-base font-bold text-slate-900 dark:text-white">
                Model Selection Wins
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Number of medicine-facility series won by each forecasting model
              </p>
            </div>

            <div className="h-[240px] w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
                <BarChart
                  data={aggregateModelBenchmarks}
                  margin={{ top: 12, right: 20, left: 0, bottom: 6 }}
                >
                  <ChartSvgDefs prefix="fc-wins" />
                  <CartesianGrid
                    strokeDasharray="3 3"
                    vertical={false}
                    stroke={chartTheme.gridColor}
                  />
                  <XAxis
                    dataKey="label"
                    tick={{ fontSize: 12, fill: chartTheme.strongTickColor }}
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
                    content={<ForecastChartTooltip />}
                    cursor={{ fill: chartTheme.cursorFill }}
                  />
                  <Bar
                    dataKey="selectedWins"
                    name="Selected Series"
                    radius={[10, 10, 0, 0]}
                    maxBarSize={60}
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                    style={{ filter: "url(#fc-wins-bar-shadow)" }}
                  >
                    {aggregateModelBenchmarks.map((entry) => (
                      <Cell
                        key={entry.model_name}
                        fill={`url(#fc-wins-v-${resolveToneKey(entry.color)})`}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* FilterBar & Forecast Records Table */}
      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search medicine, facility, model, or date..."
        pills={[
          { label: "All Models", value: "ALL", count: forecasts.length },
          ...modelTypes.map((m) => ({
            label: formatModelName(m),
            value: m,
            count: forecasts.filter(
              (f) => String(f.model_used || f.model_name || "").toUpperCase() === m
            ).length,
          })),
        ]}
        activePill={modelFilter}
        onPillChange={setModelFilter}
        onExport={handleExport}
        exportDisabled={filteredForecasts.length === 0}
      />

      <DataTable
        title="Demand Forecast Ledger"
        subtitle={`${formatNumber(filteredForecasts.length, 0)} forecast records · Click any row to load its 30-day series above`}
        headerRight={
          <div className="hidden items-center gap-1.5 text-xs text-slate-500 dark:text-slate-400 sm:flex">
            <TrendingUp size={15} className="text-blue-600 dark:text-cyan-400" />
            <span>30-day rolling predictions</span>
          </div>
        }
        columns={columns}
        data={filteredForecasts}
        rowKey={(r, i) =>
          r.id ??
          `${r.facility_id || "f"}-${r.medicine_id || "m"}-${r.forecast_date || i}-${i}`
        }
        onRowClick={(row) => {
          if (row.facility_id) setSelectedFacility(row.facility_id);
          if (row.medicine_id) setSelectedMedicine(row.medicine_id);
          window.scrollTo({ top: 0, behavior: "smooth" });
        }}
        minWidth="min-w-[860px]"
      />

      <div className="flex items-start gap-3 rounded-2xl border border-blue-200/80 bg-blue-50/70 p-4 dark:border-blue-400/25 dark:bg-blue-500/10">
        <Info size={18} className="mt-0.5 shrink-0 text-blue-600 dark:text-cyan-400" />
        <div className="text-xs leading-relaxed text-blue-900 dark:text-blue-100">
          <span className="font-bold">Model Selection Methodology:</span> Each
          facility-medicine pair is evaluated across Moving Average,
          Holt-Winters, and LightGBM, selecting the lowest-error model to drive
          stockout and procurement calculations.
        </div>
      </div>
    </div>
  );
}
