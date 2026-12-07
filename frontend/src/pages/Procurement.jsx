import { useCallback, useEffect, useMemo, useState } from "react";
import {
  RefreshCw,
  Package,
  ShoppingCart,
  AlertTriangle,
  Eye,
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
  formatNumber,
  getField,
} from "../utils/formatters";

const STATUS_COLORS = {
  REORDER_NOW: "#dc2626",
  MONITOR: "#f59e0b",
  STOCK_SUFFICIENT: "#10b981",
  NO_DEMAND: "#94a3b8",
};

function getProcurementStatus(item) {
  return String(
    item.procurement_status ??
      item.urgency ??
      item.priority ??
      item.status ??
      "UNKNOWN"
  )
    .trim()
    .toUpperCase();
}

function getOrderQty(item) {
  return Number(
    item.recommended_order_quantity ??
      item.recommended_quantity ??
      item.order_quantity ??
      0
  );
}

function ProcurementTooltip({ active, payload }) {
  if (!active || !payload || payload.length === 0) return null;
  const row = payload[0]?.payload;

  return (
    <div className="mr-tooltip rounded-xl px-3.5 py-2.5 text-xs">
      <p className="font-bold text-slate-900 dark:text-white">{row?.fullName || row?.name}</p>
      {row?.facility && (
        <p className="mt-0.5 text-slate-500 dark:text-slate-400">{row.facility}</p>
      )}
      <div className="mt-1.5 flex items-center gap-2">
        <span
          className="h-2.5 w-2.5 rounded-full"
          style={{ backgroundColor: row?.color || "#2563eb" }}
        />
        <span className="text-slate-600 dark:text-slate-300">{row?.metricLabel || "Value"}:</span>
        <span className="num-tabular font-bold text-slate-900 dark:text-white">
          {formatNumber(payload[0].value)}
          {row?.unit ? ` ${row.unit}` : ""}
        </span>
      </div>
      {row?.extra && (
        <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">{row.extra}</p>
      )}
    </div>
  );
}

export default function Procurement() {
  const chartTheme = useChartTheme();
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [facilityFilter, setFacilityFilter] = useState("ALL");
  const [selectedRecord, setSelectedRecord] = useState(null);

  const loadProcurement = useCallback(async () => {
    const response = await api.get("/api/procurement/");
    return extractRecords(response.data, ["recommendations", "procurement"]);
  }, []);

  useEffect(() => {
    let active = true;

    loadProcurement()
      .then((rows) => {
        if (!active) return;
        setRecords(rows);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err.response?.data?.detail ||
            "Unable to load procurement recommendations."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadProcurement]);

  const handleRefresh = async () => {
    try {
      setRefreshing(true);
      setError("");
      const rows = await loadProcurement();
      setRecords(rows);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load procurement recommendations."
      );
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  };

  const counts = useMemo(() => {
    const reorderNow = records.filter(
      (r) => getProcurementStatus(r) === "REORDER_NOW"
    ).length;
    const monitor = records.filter(
      (r) => getProcurementStatus(r) === "MONITOR"
    ).length;
    const sufficient = records.filter(
      (r) => getProcurementStatus(r) === "STOCK_SUFFICIENT"
    ).length;
    const noDemand = records.filter(
      (r) => getProcurementStatus(r) === "NO_DEMAND"
    ).length;
    const totalQty = records.reduce((s, r) => s + getOrderQty(r), 0);

    return { reorderNow, monitor, sufficient, noDemand, totalQty };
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
      const status = getProcurementStatus(item);
      const facility = getField(item, ["facility_name", "facility_id"], "");

      if (statusFilter !== "ALL" && status !== statusFilter) return false;
      if (facilityFilter !== "ALL" && facility !== facilityFilter) return false;

      if (!query) return true;

      return [
        item.medicine_name,
        item.medicine_id,
        item.facility_name,
        item.facility_id,
        status,
      ]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(query));
    });
  }, [records, search, statusFilter, facilityFilter]);

  const topOrdersChartData = useMemo(() => {
    return [...filteredRecords]
      .filter((r) => getOrderQty(r) > 0)
      .sort((a, b) => getOrderQty(b) - getOrderQty(a))
      .slice(0, 10)
      .map((item) => {
        const med = getField(item, ["medicine_name", "medicine_id"], "Unknown");
        const fac = getField(item, ["facility_name", "facility_id"], "");
        const status = getProcurementStatus(item);
        return {
          name: med.length > 17 ? `${med.slice(0, 16)}…` : med,
          fullName: med,
          facility: fac,
          qty: Number(getOrderQty(item).toFixed(1)),
          color: STATUS_COLORS[status] || "#2563eb",
          metricLabel: "Recommended Order",
          unit: "units",
        };
      });
  }, [filteredRecords]);

  const statusBreakdownChartData = useMemo(() => {
    const sumOrder = (status) =>
      records
        .filter((r) => getProcurementStatus(r) === status)
        .reduce((s, r) => s + getOrderQty(r), 0);

    return [
      {
        name: "Reorder Now",
        value: counts.reorderNow,
        color: STATUS_COLORS.REORDER_NOW,
        tone: "red",
        unitLabel: "Items",
        extra: `${formatNumber(sumOrder("REORDER_NOW"))} recommended units`,
      },
      {
        name: "Monitor",
        value: counts.monitor,
        color: STATUS_COLORS.MONITOR,
        tone: "amber",
        unitLabel: "Items",
        extra: `${formatNumber(sumOrder("MONITOR"))} recommended units`,
      },
      {
        name: "Stock Sufficient",
        value: counts.sufficient,
        color: STATUS_COLORS.STOCK_SUFFICIENT,
        tone: "emerald",
        unitLabel: "Items",
        extra: "Above reorder point",
      },
      {
        name: "No Demand",
        value: counts.noDemand,
        color: STATUS_COLORS.NO_DEMAND,
        tone: "slate",
        unitLabel: "Items",
        extra: "Zero consumption recorded",
      },
    ].filter((item) => item.value > 0);
  }, [records, counts]);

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
        key: "current_stock",
        label: "Current Stock",
        sortable: true,
        align: "right",
        sortValue: (r) => Number(r.current_stock ?? r.available_stock ?? 0),
        render: (r) => (
          <span className="num-tabular font-medium text-slate-800 dark:text-slate-200">
            {formatNumber(r.current_stock ?? r.available_stock)}
          </span>
        ),
      },
      {
        key: "inventory_position",
        label: "Inventory Pos.",
        sortable: true,
        align: "right",
        sortValue: (r) => Number(r.inventory_position ?? 0),
        render: (r) => {
          const incoming = Number(r.approved_incoming_transfers ?? 0);
          const outgoing = Number(r.approved_outgoing_transfers ?? 0);
          return (
            <div>
              <p className="num-tabular font-semibold text-slate-900 dark:text-white">
                {r.inventory_position != null
                  ? formatNumber(r.inventory_position)
                  : "—"}
              </p>
              {(incoming > 0 || outgoing > 0) && (
                <p className="num-tabular text-[10px] text-slate-400">
                  +{formatNumber(incoming)} / -{formatNumber(outgoing)} xfer
                </p>
              )}
            </div>
          );
        },
      },
      {
        key: "reorder_point",
        label: "Reorder Point",
        sortable: true,
        align: "right",
        sortValue: (r) => Number(r.reorder_point ?? 0),
        render: (r) => (
          <span className="num-tabular text-slate-600 dark:text-slate-300">
            {r.reorder_point != null ? formatNumber(r.reorder_point) : "—"}
          </span>
        ),
      },
      {
        key: "target_stock",
        label: "Target Stock",
        sortable: true,
        align: "right",
        sortValue: (r) => Number(r.target_stock ?? 0),
        render: (r) => (
          <span className="num-tabular text-slate-600 dark:text-slate-300">
            {r.target_stock != null ? formatNumber(r.target_stock) : "—"}
          </span>
        ),
      },
      {
        key: "lead_time_days",
        label: "Lead Time",
        sortable: true,
        align: "right",
        sortValue: (r) => Number(r.lead_time_days ?? 0),
        render: (r) => (
          <div>
            <p className="num-tabular text-xs font-medium text-slate-700 dark:text-slate-200">
              {r.lead_time_days != null
                ? `${formatNumber(r.lead_time_days, 0)} d`
                : "—"}
            </p>
            {r.safety_stock_days != null && (
              <p className="num-tabular text-[10px] text-slate-400">
                +{formatNumber(r.safety_stock_days, 0)}d safety
              </p>
            )}
          </div>
        ),
      },
      {
        key: "recommended_order_quantity",
        label: "Recommended Order",
        sortable: true,
        align: "right",
        sortValue: (r) => getOrderQty(r),
        render: (r) => {
          const qty = getOrderQty(r);
          return (
            <span
              className={`num-tabular font-bold ${
                qty > 0 ? "text-blue-700 dark:text-cyan-300" : "text-slate-400"
              }`}
            >
              {formatNumber(qty)}
            </span>
          );
        },
      },
      {
        key: "procurement_status",
        label: "Status",
        sortable: true,
        sortValue: (r) => getProcurementStatus(r),
        render: (r) => <StatusBadge status={getProcurementStatus(r)} />,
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
      "mediraksha-procurement-recommendations.csv",
      [
        {
          label: "Medicine",
          exportValue: (r) => r.medicine_name ?? r.medicine_id,
        },
        {
          label: "Facility",
          exportValue: (r) => r.facility_name ?? r.facility_id,
        },
        {
          label: "Current Stock",
          exportValue: (r) => r.current_stock ?? r.available_stock ?? 0,
        },
        {
          label: "Inventory Position",
          exportValue: (r) => r.inventory_position ?? "",
        },
        { label: "Reorder Point", exportValue: (r) => r.reorder_point ?? "" },
        { label: "Target Stock", exportValue: (r) => r.target_stock ?? "" },
        {
          label: "Lead Time (Days)",
          exportValue: (r) => r.lead_time_days ?? "",
        },
        {
          label: "Safety Stock (Days)",
          exportValue: (r) => r.safety_stock_days ?? "",
        },
        {
          label: "Average Daily Demand",
          exportValue: (r) => r.average_daily_demand ?? 0,
        },
        {
          label: "Recommended Order Qty",
          exportValue: (r) => getOrderQty(r),
        },
        {
          label: "Procurement Status",
          exportValue: (r) => getProcurementStatus(r),
        },
      ],
      filteredRecords
    );
  };

  const explainPayload = useMemo(() => {
    if (!selectedRecord) return null;
    return {
      category: "procurement",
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
        title="Unable to Load Procurement Intelligence"
        message={error}
        onRetry={handleRefresh}
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Procurement Intelligence"
        subtitle="Evaluate reorder points, inventory positions, lead times, and recommended replenishment orders."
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
          subtitle="Procurement evaluation records"
          icon={Package}
          tone="navy"
          active={statusFilter === "ALL"}
          onClick={() => setStatusFilter("ALL")}
        />
        <KpiCard
          title="Reorder Now"
          value={counts.reorderNow}
          subtitle="Below reorder point threshold"
          icon={AlertTriangle}
          tone="red"
          active={statusFilter === "REORDER_NOW"}
          onClick={() =>
            setStatusFilter((prev) =>
              prev === "REORDER_NOW" ? "ALL" : "REORDER_NOW"
            )
          }
        />
        <KpiCard
          title="Monitor Closely"
          value={counts.monitor}
          subtitle="Approaching reorder threshold"
          icon={Eye}
          tone="amber"
          active={statusFilter === "MONITOR"}
          onClick={() =>
            setStatusFilter((prev) => (prev === "MONITOR" ? "ALL" : "MONITOR"))
          }
        />
        <KpiCard
          title="Recommended Order Qty"
          value={counts.totalQty}
          subtitle="Aggregate suggested units"
          suffix="units"
          icon={ShoppingCart}
          tone="blue"
        />
      </div>

      {/* Analytics Charts */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Top Recommended Order Quantities
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Highest suggested replenishment volumes in the active filter
            </p>
          </div>

          {topOrdersChartData.length > 0 ? (
            <div className="h-[290px] w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
                <BarChart
                  data={topOrdersChartData}
                  layout="vertical"
                  margin={{ top: 4, right: 24, left: 10, bottom: 4 }}
                >
                  <ChartSvgDefs prefix="proc-top" />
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
                    content={<ProcurementTooltip />}
                    cursor={{ fill: chartTheme.cursorFill }}
                  />
                  <Bar
                    dataKey="qty"
                    radius={[0, 8, 8, 0]}
                    maxBarSize={22}
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                    style={{ filter: "url(#proc-top-bar-shadow)" }}
                  >
                    {topOrdersChartData.map((entry, idx) => (
                      <Cell
                        key={`${entry.fullName}-${idx}`}
                        fill={`url(#proc-top-h-${resolveToneKey(entry.color)})`}
                      />
                    ))}
                  </Bar>
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-[290px] items-center justify-center rounded-xl border border-dashed border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-xs text-slate-400">
              No reorder quantities greater than 0 in the active filter.
            </div>
          )}
        </div>

        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Procurement Status Distribution
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Share of medicine-facility items across replenishment tiers
            </p>
          </div>

          <EnterpriseDonutChart
            data={statusBreakdownChartData}
            total={records.length}
            centerLabel="Total Items"
            unitLabel="Items"
            height={230}
          />
        </div>
      </div>

      {/* Filters */}
      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search medicine, code, or facility..."
        pills={[
          { label: "All Items", value: "ALL", count: records.length },
          {
            label: "Reorder Now",
            value: "REORDER_NOW",
            count: counts.reorderNow,
          },
          { label: "Monitor", value: "MONITOR", count: counts.monitor },
          {
            label: "Stock Sufficient",
            value: "STOCK_SUFFICIENT",
            count: counts.sufficient,
          },
          { label: "No Demand", value: "NO_DEMAND", count: counts.noDemand },
        ]}
        activePill={statusFilter}
        onPillChange={setStatusFilter}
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
        title="Procurement Recommendations"
        subtitle={`${formatNumber(filteredRecords.length, 0)} recommendations displayed · Click any row or Explain for AI context`}
        columns={columns}
        data={filteredRecords}
        rowKey={(r, i) =>
          r.id ?? `${r.facility_id || "f"}-${r.medicine_id || "m"}-${i}`
        }
        onRowClick={(row) => setSelectedRecord(row)}
        minWidth="min-w-[1160px]"
      />

      {/* Callout */}
      <div className="flex items-start gap-3 rounded-2xl border border-blue-200/80 bg-blue-50/70 p-4 dark:border-blue-400/25 dark:bg-blue-500/10">
        <Info size={18} className="mt-0.5 shrink-0 text-blue-600 dark:text-cyan-400" />
        <div className="text-xs leading-relaxed text-blue-900 dark:text-blue-100">
          <span className="font-bold">Replenishment Policy:</span> Inventory
          position accounts for current stock plus approved incoming/outgoing
          redistribution transfers. Orders trigger{" "}
          <strong>REORDER NOW</strong> when inventory position falls at or
          below the lead-time + safety-stock reorder point.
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
          selectedRecord && (
            <StatusBadge status={getProcurementStatus(selectedRecord)} />
          )
        }
        explainPayload={explainPayload}
        details={
          selectedRecord
            ? [
                {
                  label: "Current Stock",
                  value: formatNumber(selectedRecord.current_stock),
                },
                {
                  label: "Inventory Position",
                  value: formatNumber(selectedRecord.inventory_position),
                },
                {
                  label: "Reorder Point",
                  value: formatNumber(selectedRecord.reorder_point),
                },
                {
                  label: "Target Stock",
                  value: formatNumber(selectedRecord.target_stock),
                },
                {
                  label: "Lead Time / Safety",
                  value: `${formatNumber(selectedRecord.lead_time_days, 0)}d / ${formatNumber(
                    selectedRecord.safety_stock_days,
                    0
                  )}d`,
                },
                {
                  label: "Recommended Order",
                  value: `${formatNumber(getOrderQty(selectedRecord))} units`,
                },
                {
                  label: "Avg Daily Demand",
                  value: formatNumber(selectedRecord.average_daily_demand),
                },
                {
                  label: "Approved Transfers",
                  value: `+${formatNumber(
                    selectedRecord.approved_incoming_transfers
                  )} / -${formatNumber(
                    selectedRecord.approved_outgoing_transfers
                  )}`,
                },
              ]
            : []
        }
      />
    </div>
  );
}
