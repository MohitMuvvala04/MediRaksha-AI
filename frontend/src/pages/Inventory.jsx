import { useCallback, useEffect, useMemo, useState } from "react";
import {
  Package,
  RefreshCw,
  Boxes,
  AlertTriangle,
  Clock,
  ShieldAlert,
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
} from "recharts";

import api from "../services/api";
import PageHeader from "../components/ui/PageHeader";
import KpiCard from "../components/ui/KpiCard";
import StatusBadge from "../components/ui/StatusBadge";
import FilterBar from "../components/ui/FilterBar";
import DataTable from "../components/ui/DataTable";
import { ErrorBanner, PageSkeleton } from "../components/ui/Feedback";
import {
  ChartSvgDefs,
  EnterpriseDonutChart,
} from "../components/charts/ChartPrimitives";
import { useChartTheme } from "../components/charts/chartTheme";
import {
  exportToCsv,
  extractRecords,
  formatDate,
  formatNumber,
  getField,
} from "../utils/formatters";

const LOW_STOCK_THRESHOLD = 10;
const EXPIRING_SOON_DAYS = 30;

const HEALTH_COLORS = {
  HEALTHY: "#10b981",
  LOW_STOCK: "#f59e0b",
  EXPIRING_SOON: "#f97316",
  EXPIRED: "#dc2626",
};

function getQuantity(item) {
  return Number(
    getField(
      item,
      ["quantity", "available_stock", "current_stock", "stock_quantity"],
      0
    )
  );
}

function getDaysToExpiry(expiryDate) {
  if (!expiryDate) return null;
  const exp = new Date(expiryDate);
  if (Number.isNaN(exp.getTime())) return null;

  const today = new Date();
  today.setHours(0, 0, 0, 0);
  exp.setHours(0, 0, 0, 0);

  return Math.ceil((exp.getTime() - today.getTime()) / (1000 * 60 * 60 * 24));
}

function getBatchClassification(item) {
  const qty = getQuantity(item);
  const expiry = getField(item, ["expiry_date", "expiration_date"], "");
  const daysLeft = getDaysToExpiry(expiry);

  const isExpired = daysLeft !== null && daysLeft < 0;
  const isExpiringSoon =
    daysLeft !== null && daysLeft >= 0 && daysLeft <= EXPIRING_SOON_DAYS;
  const isLowStock = qty <= LOW_STOCK_THRESHOLD;

  let primaryHealth = "HEALTHY";
  if (isExpired) primaryHealth = "EXPIRED";
  else if (isExpiringSoon) primaryHealth = "EXPIRING_SOON";
  else if (isLowStock) primaryHealth = "LOW_STOCK";

  return {
    qty,
    daysLeft,
    isExpired,
    isExpiringSoon,
    isLowStock,
    isHealthy: !isExpired && !isExpiringSoon && !isLowStock,
    primaryHealth,
  };
}

function InventoryTooltip({ active, payload }) {
  if (!active || !payload || payload.length === 0) return null;
  const row = payload[0]?.payload;

  return (
    <div className="mr-tooltip rounded-xl px-3.5 py-2.5 text-xs">
      <p className="font-bold text-slate-900 dark:text-white">{row?.fullName || row?.name}</p>
      <div className="mt-1.5 flex items-center gap-2">
        <span
          className="h-2.5 w-2.5 rounded-full"
          style={{ backgroundColor: row?.color || "#2563eb" }}
        />
        <span className="text-slate-600 dark:text-slate-300">{row?.metricLabel || "Units"}:</span>
        <span className="num-tabular font-bold text-slate-900 dark:text-white">
          {formatNumber(payload[0].value)}
        </span>
      </div>
      {row?.extra && (
        <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">{row.extra}</p>
      )}
    </div>
  );
}

export default function Inventory() {
  const chartTheme = useChartTheme();
  const [inventory, setInventory] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [facilityFilter, setFacilityFilter] = useState("ALL");
  const [healthFilter, setHealthFilter] = useState("ALL");

  const loadInventory = useCallback(async () => {
    const response = await api.get("/api/inventory/");
    return extractRecords(response.data, ["inventory", "batches"]);
  }, []);

  useEffect(() => {
    let active = true;

    loadInventory()
      .then((rows) => {
        if (!active) return;
        setInventory(rows);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err.response?.data?.detail ||
            "Unable to load inventory. Please check the API endpoint."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadInventory]);

  const handleRefresh = async () => {
    try {
      setRefreshing(true);
      setError("");
      const rows = await loadInventory();
      setInventory(rows);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load inventory. Please check the API endpoint."
      );
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  };

  const enrichedInventory = useMemo(
    () =>
      inventory.map((item) => ({
        ...item,
        _health: getBatchClassification(item),
      })),
    [inventory]
  );

  const metrics = useMemo(() => {
    let totalUnits = 0;
    let lowStockCount = 0;
    let expiringSoonCount = 0;
    let expiredCount = 0;
    let healthyCount = 0;

    enrichedInventory.forEach((item) => {
      const h = item._health;
      totalUnits += h.qty;
      if (h.isLowStock) lowStockCount += 1;
      if (h.isExpiringSoon) expiringSoonCount += 1;
      if (h.isExpired) expiredCount += 1;
      if (h.isHealthy) healthyCount += 1;
    });

    return {
      totalBatches: enrichedInventory.length,
      totalUnits,
      lowStockCount,
      expiringSoonCount,
      expiredCount,
      healthyCount,
    };
  }, [enrichedInventory]);

  const facilities = useMemo(() => {
    const names = enrichedInventory
      .map((item) =>
        getField(item, ["facility_name", "facility", "facility_id"], "")
      )
      .filter(Boolean);
    return [...new Set(names)].sort((a, b) => a.localeCompare(b));
  }, [enrichedInventory]);

  const filteredInventory = useMemo(() => {
    const query = search.trim().toLowerCase();

    return enrichedInventory.filter((item) => {
      const facility = getField(
        item,
        ["facility_name", "facility", "facility_id"],
        ""
      );
      const h = item._health;

      if (facilityFilter !== "ALL" && String(facility) !== facilityFilter) {
        return false;
      }

      if (healthFilter === "HEALTHY" && !h.isHealthy) return false;
      if (healthFilter === "LOW_STOCK" && !h.isLowStock) return false;
      if (healthFilter === "EXPIRING_SOON" && !h.isExpiringSoon) return false;
      if (healthFilter === "EXPIRED" && !h.isExpired) return false;

      if (!query) return true;

      return [
        getField(item, ["medicine_name", "medicine", "medicine_id"], ""),
        item.medicine_id,
        facility,
        item.facility_id,
        getField(item, ["batch_number", "batch_id"], ""),
      ]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(query));
    });
  }, [enrichedInventory, search, facilityFilter, healthFilter]);

  const stockByFacilityChartData = useMemo(() => {
    const grouped = new Map();

    filteredInventory.forEach((item) => {
      const fac = getField(
        item,
        ["facility_name", "facility", "facility_id"],
        "Unknown"
      );
      const cur = grouped.get(fac) || {
        name: fac.length > 16 ? `${fac.slice(0, 15)}…` : fac,
        fullName: fac,
        units: 0,
        batches: 0,
      };
      cur.units += item._health.qty;
      cur.batches += 1;
      grouped.set(fac, cur);
    });

    return Array.from(grouped.values())
      .map((entry) => ({
        ...entry,
        units: Number(entry.units.toFixed(1)),
        metricLabel: "Available Units",
        extra: `${entry.batches} batches`,
        color: "#2563eb",
      }))
      .sort((a, b) => b.units - a.units)
      .slice(0, 10);
  }, [filteredInventory]);

  const healthBreakdownChartData = useMemo(() => {
    const primaryCounts = {
      HEALTHY: 0,
      LOW_STOCK: 0,
      EXPIRING_SOON: 0,
      EXPIRED: 0,
    };

    filteredInventory.forEach((item) => {
      primaryCounts[item._health.primaryHealth] += 1;
    });

    return [
      {
        name: "Healthy",
        value: primaryCounts.HEALTHY,
        color: HEALTH_COLORS.HEALTHY,
        tone: "emerald",
        unitLabel: "Batches",
      },
      {
        name: "Low Stock",
        value: primaryCounts.LOW_STOCK,
        color: HEALTH_COLORS.LOW_STOCK,
        tone: "amber",
        unitLabel: "Batches",
      },
      {
        name: "Expiring Soon",
        value: primaryCounts.EXPIRING_SOON,
        color: HEALTH_COLORS.EXPIRING_SOON,
        tone: "orange",
        unitLabel: "Batches",
      },
      {
        name: "Expired",
        value: primaryCounts.EXPIRED,
        color: HEALTH_COLORS.EXPIRED,
        tone: "red",
        unitLabel: "Batches",
      },
    ].filter((d) => d.value > 0);
  }, [filteredInventory]);

  const columns = useMemo(
    () => [
      {
        key: "medicine_name",
        label: "Medicine & Batch",
        sortable: true,
        sortValue: (r) =>
          getField(r, ["medicine_name", "medicine", "medicine_id"], ""),
        render: (r) => (
          <div>
            <p className="font-semibold text-slate-900 dark:text-white">
              {getField(r, ["medicine_name", "medicine", "medicine_id"])}
            </p>
            <p className="num-tabular text-[11px] text-slate-400">
              Batch: {getField(r, ["batch_number", "batch_id"])}
            </p>
          </div>
        ),
      },
      {
        key: "facility_name",
        label: "Facility",
        sortable: true,
        sortValue: (r) =>
          getField(r, ["facility_name", "facility", "facility_id"], ""),
        render: (r) => (
          <span className="text-slate-700 dark:text-slate-300">
            {getField(r, ["facility_name", "facility", "facility_id"])}
          </span>
        ),
      },
      {
        key: "quantity",
        label: "Available Units",
        sortable: true,
        align: "right",
        sortValue: (r) => r._health.qty,
        render: (r) => (
          <span
            className={`num-tabular font-bold ${
              r._health.isLowStock ? "text-amber-700 dark:text-amber-300" : "text-slate-900 dark:text-white"
            }`}
          >
            {formatNumber(r._health.qty)}
          </span>
        ),
      },
      {
        key: "received_date",
        label: "Received Date",
        sortable: true,
        sortValue: (r) => r.received_date || "",
        render: (r) => (
          <span className="num-tabular text-xs text-slate-600 dark:text-slate-300">
            {formatDate(r.received_date)}
          </span>
        ),
      },
      {
        key: "expiry_date",
        label: "Expiry Date",
        sortable: true,
        sortValue: (r) =>
          getField(r, ["expiry_date", "expiration_date"], "9999-12-31"),
        render: (r) => {
          const days = r._health.daysLeft;
          return (
            <div>
              <p className="num-tabular text-xs font-medium text-slate-800 dark:text-slate-200">
                {formatDate(getField(r, ["expiry_date", "expiration_date"], ""))}
              </p>
              {days !== null && (
                <p
                  className={`num-tabular text-[11px] ${
                    days < 0
                      ? "font-semibold text-red-600 dark:text-red-400"
                      : days <= EXPIRING_SOON_DAYS
                        ? "font-semibold text-amber-600 dark:text-amber-400"
                        : "text-slate-400"
                  }`}
                >
                  {days < 0
                    ? `${Math.abs(days)}d overdue`
                    : `${days}d remaining`}
                </p>
              )}
            </div>
          );
        },
      },
      {
        key: "health",
        label: "Batch Health",
        sortable: true,
        sortValue: (r) => r._health.primaryHealth,
        render: (r) => (
          <div className="flex flex-wrap items-center gap-1.5">
            <StatusBadge
              status={
                r._health.primaryHealth === "LOW_STOCK"
                  ? "WARNING"
                  : r._health.primaryHealth
              }
              label={
                r._health.primaryHealth === "LOW_STOCK"
                  ? "Low Stock"
                  : r._health.primaryHealth === "EXPIRING_SOON"
                    ? "Expiring Soon"
                    : r._health.primaryHealth === "EXPIRED"
                      ? "Expired"
                      : "Healthy"
              }
            />
            {r._health.isLowStock &&
              r._health.primaryHealth !== "LOW_STOCK" && (
                <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-700 ring-1 ring-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/25">
                  Low Qty
                </span>
              )}
          </div>
        ),
      },
    ],
    []
  );

  const handleExport = () => {
    exportToCsv(
      "mediraksha-inventory-batches.csv",
      [
        {
          label: "Medicine",
          exportValue: (r) =>
            getField(r, ["medicine_name", "medicine", "medicine_id"], ""),
        },
        {
          label: "Facility",
          exportValue: (r) =>
            getField(r, ["facility_name", "facility", "facility_id"], ""),
        },
        {
          label: "Batch ID",
          exportValue: (r) => getField(r, ["batch_number", "batch_id"], ""),
        },
        { label: "Available Units", exportValue: (r) => r._health.qty },
        { label: "Received Date", exportValue: (r) => r.received_date ?? "" },
        {
          label: "Expiry Date",
          exportValue: (r) =>
            getField(r, ["expiry_date", "expiration_date"], ""),
        },
        {
          label: "Days to Expiry",
          exportValue: (r) => r._health.daysLeft ?? "",
        },
        {
          label: "Batch Health",
          exportValue: (r) => r._health.primaryHealth,
        },
      ],
      filteredInventory
    );
  };

  if (loading) {
    return <PageSkeleton cards={4} rows={7} />;
  }

  if (error && inventory.length === 0) {
    return (
      <ErrorBanner
        title="Unable to Load Inventory"
        message={error}
        onRetry={handleRefresh}
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Inventory Management"
        subtitle="Batch-level stock ledger monitoring quantities, receipt dates, and shelf-life health across facilities."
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

      {/* 5 Inventory KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
        <KpiCard
          title="Total Batches"
          value={metrics.totalBatches}
          subtitle="Active inventory lots"
          icon={Package}
          tone="navy"
          active={healthFilter === "ALL"}
          onClick={() => setHealthFilter("ALL")}
        />
        <KpiCard
          title="Available Units"
          value={metrics.totalUnits}
          subtitle="Total stock on hand"
          icon={Boxes}
          tone="blue"
        />
        <KpiCard
          title="Low-Stock Batches"
          value={metrics.lowStockCount}
          subtitle={`≤ ${LOW_STOCK_THRESHOLD} units remaining`}
          icon={AlertTriangle}
          tone="amber"
          active={healthFilter === "LOW_STOCK"}
          onClick={() =>
            setHealthFilter((p) => (p === "LOW_STOCK" ? "ALL" : "LOW_STOCK"))
          }
        />
        <KpiCard
          title="Expiring Soon"
          value={metrics.expiringSoonCount}
          subtitle={`Within ${EXPIRING_SOON_DAYS} days`}
          icon={Clock}
          tone="amber"
          active={healthFilter === "EXPIRING_SOON"}
          onClick={() =>
            setHealthFilter((p) =>
              p === "EXPIRING_SOON" ? "ALL" : "EXPIRING_SOON"
            )
          }
        />
        <KpiCard
          title="Expired Batches"
          value={metrics.expiredCount}
          subtitle="Past expiry date"
          icon={ShieldAlert}
          tone="red"
          active={healthFilter === "EXPIRED"}
          onClick={() =>
            setHealthFilter((p) => (p === "EXPIRED" ? "ALL" : "EXPIRED"))
          }
        />
      </div>

      {/* Stock Distribution & Batch Health Charts */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Stock Distribution by Facility
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Total available units held across facilities in the current view
            </p>
          </div>

          {stockByFacilityChartData.length > 0 ? (
            <div className="h-[290px] w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
                <BarChart
                  data={stockByFacilityChartData}
                  margin={{ top: 10, right: 16, left: 0, bottom: 24 }}
                >
                  <ChartSvgDefs prefix="inv-fac" />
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
                    content={<InventoryTooltip />}
                    cursor={{ fill: chartTheme.cursorFill }}
                  />
                  <Bar
                    dataKey="units"
                    fill="url(#inv-fac-v-blue)"
                    radius={[8, 8, 0, 0]}
                    maxBarSize={44}
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                    style={{ filter: "url(#inv-fac-bar-shadow)" }}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-[290px] items-center justify-center rounded-xl border border-dashed border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-xs text-slate-400">
              No facility inventory records match the active filter.
            </div>
          )}
        </div>

        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Batch Health Breakdown
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Batches categorized by expiry window and low-stock threshold
            </p>
          </div>

          <EnterpriseDonutChart
            data={healthBreakdownChartData}
            total={filteredInventory.length}
            centerLabel="Filtered Batches"
            unitLabel="Batches"
            height={230}
          />
        </div>
      </div>

      {/* Filters */}
      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search medicine, batch ID, or facility..."
        pills={[
          { label: "All Batches", value: "ALL", count: metrics.totalBatches },
          { label: "Healthy", value: "HEALTHY", count: metrics.healthyCount },
          {
            label: "Low Stock",
            value: "LOW_STOCK",
            count: metrics.lowStockCount,
          },
          {
            label: "Expiring Soon",
            value: "EXPIRING_SOON",
            count: metrics.expiringSoonCount,
          },
          { label: "Expired", value: "EXPIRED", count: metrics.expiredCount },
        ]}
        activePill={healthFilter}
        onPillChange={setHealthFilter}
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
        exportDisabled={filteredInventory.length === 0}
      />

      {/* Inventory Table */}
      <DataTable
        title="Batch-Level Medicine Inventory"
        subtitle={`${formatNumber(filteredInventory.length, 0)} batches displayed · Sorted by expiry date ascending by default`}
        columns={columns}
        data={filteredInventory}
        rowKey={(r, i) =>
          `${r.batch_id || r.batch_number || "b"}-${r.facility_id || "f"}-${i}`
        }
        minWidth="min-w-[920px]"
      />

      {/* Threshold Note */}
      <div className="flex items-start gap-3 rounded-2xl border border-blue-200/80 bg-blue-50/70 p-4 dark:border-blue-400/25 dark:bg-blue-500/10">
        <Info size={18} className="mt-0.5 shrink-0 text-blue-600 dark:text-cyan-400" />
        <div className="text-xs leading-relaxed text-blue-900 dark:text-blue-100">
          <span className="font-bold">Batch Health Rules:</span> Batches with{" "}
          <strong>≤ {LOW_STOCK_THRESHOLD} units</strong> are flagged Low Stock,
          batches expiring within{" "}
          <strong>{EXPIRING_SOON_DAYS} days</strong> are marked Expiring Soon,
          and batches past their expiry date are marked Expired.
        </div>
      </div>
    </div>
  );
}
