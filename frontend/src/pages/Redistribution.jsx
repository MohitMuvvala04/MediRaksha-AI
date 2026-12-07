import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  RefreshCw,
  Truck,
  ArrowRightLeft,
  Clock,
  CheckCircle2,
  XCircle,
  Sparkles,
  ArrowRight,
  ClipboardCheck,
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
import { ChartSvgDefs } from "../components/charts/ChartPrimitives";
import { resolveToneKey, useChartTheme } from "../components/charts/chartTheme";
import {
  exportToCsv,
  extractRecords,
  formatDate,
  formatNumber,
  getField,
} from "../utils/formatters";
import { canApproveTransfers } from "../utils/roles";
import { useAuth } from "../context/AuthContext";

function getStatus(item) {
  return String(item.status ?? "UNKNOWN").trim().toUpperCase();
}

function getFacility(item, type) {
  const isDonor = type === "donor";
  return (
    (isDonor
      ? item.donor_facility_name ??
        item.donor_name ??
        item.donor_facility?.name ??
        item.donor?.name
      : item.recipient_facility_name ??
        item.recipient_name ??
        item.recipient_facility?.name ??
        item.recipient?.name) ??
    (isDonor ? item.donor_facility_id : item.recipient_facility_id) ??
    "—"
  );
}

function getProposedQty(item) {
  return Number(
    item.proposed_quantity ?? item.quantity ?? item.transfer_quantity ?? 0
  );
}

function TransferChartTooltip({ active, payload }) {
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

export default function Redistribution() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const chartTheme = useChartTheme();

  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [facilityFilter, setFacilityFilter] = useState("ALL");
  const [selectedRecord, setSelectedRecord] = useState(null);

  const loadTransfers = useCallback(async () => {
    const response = await api.get("/api/transfers/");
    return extractRecords(response.data, ["transfers", "proposals"]);
  }, []);

  useEffect(() => {
    let active = true;

    loadTransfers()
      .then((rows) => {
        if (!active) return;
        setRecords(rows);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err.response?.data?.detail ||
            "Unable to load redistribution proposals."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadTransfers]);

  const handleRefresh = async () => {
    try {
      setRefreshing(true);
      setError("");
      const rows = await loadTransfers();
      setRecords(rows);
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load redistribution proposals."
      );
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  };

  const counts = useMemo(() => {
    const pending = records.filter((r) =>
      ["PENDING_APPROVAL", "PENDING"].includes(getStatus(r))
    ).length;
    const approved = records.filter((r) => getStatus(r) === "APPROVED").length;
    const rejected = records.filter((r) => getStatus(r) === "REJECTED").length;
    const totalUnits = records.reduce((s, r) => s + getProposedQty(r), 0);

    return { pending, approved, rejected, totalUnits };
  }, [records]);

  const facilities = useMemo(() => {
    const set = new Set();
    records.forEach((r) => {
      const donor = getFacility(r, "donor");
      const recipient = getFacility(r, "recipient");
      if (donor && donor !== "—") set.add(donor);
      if (recipient && recipient !== "—") set.add(recipient);
    });
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [records]);

  const filteredRecords = useMemo(() => {
    const query = search.trim().toLowerCase();

    return records.filter((item) => {
      const status = getStatus(item);
      const donor = getFacility(item, "donor");
      const recipient = getFacility(item, "recipient");

      if (statusFilter !== "ALL") {
        if (statusFilter === "PENDING_APPROVAL") {
          if (!["PENDING_APPROVAL", "PENDING"].includes(status)) return false;
        } else if (status !== statusFilter) {
          return false;
        }
      }

      if (
        facilityFilter !== "ALL" &&
        donor !== facilityFilter &&
        recipient !== facilityFilter
      ) {
        return false;
      }

      if (!query) return true;

      return [
        item.proposal_id,
        item.transfer_id,
        item.medicine_name,
        item.medicine_id,
        item.batch_id,
        donor,
        recipient,
        item.reason,
      ]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(query));
    });
  }, [records, search, statusFilter, facilityFilter]);

  const statusChartData = useMemo(() => {
    const sumUnits = (pred) =>
      records
        .filter(pred)
        .reduce((total, r) => total + getProposedQty(r), 0);

    return [
      {
        name: "Pending Approval",
        value: counts.pending,
        color: "#f59e0b",
        metricLabel: "Proposals",
        extra: `${formatNumber(
          sumUnits((r) =>
            ["PENDING_APPROVAL", "PENDING"].includes(getStatus(r))
          )
        )} proposed units`,
      },
      {
        name: "Approved",
        value: counts.approved,
        color: "#10b981",
        metricLabel: "Proposals",
        extra: `${formatNumber(
          sumUnits((r) => getStatus(r) === "APPROVED")
        )} approved units`,
      },
      {
        name: "Rejected",
        value: counts.rejected,
        color: "#dc2626",
        metricLabel: "Proposals",
        extra: `${formatNumber(
          sumUnits((r) => getStatus(r) === "REJECTED")
        )} rejected units`,
      },
    ];
  }, [records, counts]);

  const medicineVolumeChartData = useMemo(() => {
    const grouped = new Map();

    filteredRecords.forEach((item) => {
      const med = getField(item, ["medicine_name", "medicine_id"], "Unknown");
      const cur = grouped.get(med) || {
        name: med.length > 17 ? `${med.slice(0, 16)}…` : med,
        fullName: med,
        units: 0,
        proposals: 0,
      };
      cur.units += getProposedQty(item);
      cur.proposals += 1;
      grouped.set(med, cur);
    });

    return Array.from(grouped.values())
      .map((entry) => ({
        ...entry,
        units: Number(entry.units.toFixed(1)),
        metricLabel: "Proposed Volume",
        unit: "units",
        extra: `Across ${entry.proposals} proposal(s)`,
        color: "#2563eb",
      }))
      .sort((a, b) => b.units - a.units)
      .slice(0, 8);
  }, [filteredRecords]);

  const columns = useMemo(
    () => [
      {
        key: "medicine_name",
        label: "Medicine & Proposal",
        sortable: true,
        sortValue: (r) => getField(r, ["medicine_name", "medicine_id"], ""),
        render: (r) => (
          <div>
            <p className="font-semibold text-slate-900 dark:text-white">
              {getField(r, ["medicine_name", "medicine_id"])}
            </p>
            <p className="num-tabular text-[11px] text-slate-400">
              {r.proposal_id || r.transfer_id || "—"}
              {r.batch_id ? ` · Batch ${r.batch_id}` : ""}
            </p>
          </div>
        ),
      },
      {
        key: "route",
        label: "Proposed Transfer Route",
        sortable: true,
        sortValue: (r) => getFacility(r, "donor"),
        render: (r) => (
          <div className="flex min-w-[230px] items-center gap-2 text-xs">
            <span className="truncate font-medium text-slate-700 dark:text-slate-300">
              {getFacility(r, "donor")}
            </span>
            <ArrowRight size={13} className="shrink-0 text-blue-500 dark:text-cyan-400" />
            <span className="truncate font-semibold text-slate-900 dark:text-white">
              {getFacility(r, "recipient")}
            </span>
          </div>
        ),
      },
      {
        key: "proposed_quantity",
        label: "Proposed Qty",
        sortable: true,
        align: "right",
        sortValue: (r) => getProposedQty(r),
        render: (r) => (
          <span className="num-tabular font-bold text-slate-900 dark:text-white">
            {formatNumber(getProposedQty(r))}
          </span>
        ),
      },
      {
        key: "distance_km",
        label: "Distance / Transit",
        sortable: true,
        sortValue: (r) => Number(r.distance_km ?? 99999),
        render: (r) => (
          <div className="num-tabular text-xs">
            <p className="font-medium text-slate-700 dark:text-slate-200">
              {r.distance_km == null ? "—" : `${formatNumber(r.distance_km)} km`}
            </p>
            <p className="text-[11px] text-slate-400">
              {r.travel_time_hours == null
                ? "—"
                : `${formatNumber(r.travel_time_hours)} hrs est.`}
            </p>
          </div>
        ),
      },
      {
        key: "expiry_feasibility",
        label: "Shelf-Life Check",
        sortable: true,
        sortValue: (r) => Number(r.days_to_expiry ?? 99999),
        render: (r) => (
          <div className="space-y-1">
            {r.expiry_feasibility ? (
              <StatusBadge status={r.expiry_feasibility} />
            ) : (
              <span className="text-xs text-slate-400">—</span>
            )}
            {r.days_to_expiry != null && (
              <p className="num-tabular text-[11px] text-slate-400">
                {formatNumber(r.days_to_expiry, 0)}d to expiry
              </p>
            )}
          </div>
        ),
      },
      {
        key: "arrival_date",
        label: "Est. Arrival",
        sortable: true,
        sortValue: (r) => r.arrival_date || "",
        render: (r) => (
          <span className="num-tabular text-xs text-slate-600 dark:text-slate-300">
            {formatDate(r.arrival_date)}
          </span>
        ),
      },
      {
        key: "status",
        label: "Proposal Status",
        sortable: true,
        sortValue: (r) => getStatus(r),
        render: (r) => <StatusBadge status={getStatus(r)} />,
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
      "mediraksha-redistribution-proposals.csv",
      [
        { label: "Proposal ID", exportValue: (r) => r.proposal_id ?? r.transfer_id ?? "" },
        { label: "Medicine", exportValue: (r) => r.medicine_name ?? r.medicine_id },
        { label: "Batch ID", exportValue: (r) => r.batch_id ?? "" },
        { label: "Donor Facility", exportValue: (r) => getFacility(r, "donor") },
        { label: "Recipient Facility", exportValue: (r) => getFacility(r, "recipient") },
        { label: "Proposed Quantity", exportValue: (r) => getProposedQty(r) },
        { label: "Distance (km)", exportValue: (r) => r.distance_km ?? "" },
        { label: "Travel Time (hrs)", exportValue: (r) => r.travel_time_hours ?? "" },
        { label: "Arrival Date", exportValue: (r) => r.arrival_date ?? "" },
        { label: "Expiry Feasibility", exportValue: (r) => r.expiry_feasibility ?? "" },
        { label: "Status", exportValue: (r) => getStatus(r) },
        { label: "Reason", exportValue: (r) => r.reason ?? "" },
      ],
      filteredRecords
    );
  };

  const explainPayload = useMemo(() => {
    if (!selectedRecord) return null;
    const proposalId =
      selectedRecord.proposal_id ?? selectedRecord.transfer_id ?? selectedRecord.id;
    if (!proposalId) return null;
    return {
      category: "transfer",
      proposal_id: String(proposalId),
    };
  }, [selectedRecord]);

  if (loading) {
    return <PageSkeleton cards={4} rows={7} />;
  }

  if (error && records.length === 0) {
    return (
      <ErrorBanner
        title="Unable to Load Redistribution Proposals"
        message={error}
        onRetry={handleRefresh}
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        badge="Simulated Transfer Proposals"
        title="Smart Redistribution"
        subtitle="AI-generated inter-facility balancing proposals prioritizing near-expiry stock and shortage relief."
        actions={
          <>
            {canApproveTransfers(user) && counts.pending > 0 && (
              <button
                type="button"
                onClick={() => navigate("/approvals")}
                className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-blue-700"
              >
                <ClipboardCheck size={15} />
                <span>Review {counts.pending} Pending</span>
              </button>
            )}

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
          </>
        }
      />

      {/* Explicit Simulated vs Physical Transfer Distinction */}
      <div className="flex items-start gap-3 rounded-2xl border border-blue-200/90 bg-blue-50/75 p-4 dark:border-blue-400/25 dark:bg-blue-500/10">
        <Info size={18} className="mt-0.5 shrink-0 text-blue-600 dark:text-cyan-400" />
        <div className="text-xs leading-relaxed text-blue-950 dark:text-blue-100">
          <span className="font-bold">
            Simulated Transfer Proposals vs. Physical Transfers:
          </span>{" "}
          Records below are <strong>simulated decision-support proposals</strong>{" "}
          computed from surplus, shortage, distance, and batch shelf life.
          Approving a proposal updates simulated facility inventory balances in
          the platform — physical medicine dispatch and cold-chain transport must
          still be executed through facility logistics teams.
        </div>
      </div>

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
          title="Total Proposals"
          value={records.length}
          subtitle={`${formatNumber(counts.totalUnits)} total proposed units`}
          icon={ArrowRightLeft}
          tone="blue"
          active={statusFilter === "ALL"}
          onClick={() => setStatusFilter("ALL")}
        />
        <KpiCard
          title="Pending Approval"
          value={counts.pending}
          subtitle="Awaiting district decision"
          icon={Clock}
          tone="amber"
          active={statusFilter === "PENDING_APPROVAL"}
          onClick={() =>
            setStatusFilter((prev) =>
              prev === "PENDING_APPROVAL" ? "ALL" : "PENDING_APPROVAL"
            )
          }
        />
        <KpiCard
          title="Approved Proposals"
          value={counts.approved}
          subtitle="Simulated inventory rebalanced"
          icon={CheckCircle2}
          tone="emerald"
          active={statusFilter === "APPROVED"}
          onClick={() =>
            setStatusFilter((prev) => (prev === "APPROVED" ? "ALL" : "APPROVED"))
          }
        />
        <KpiCard
          title="Rejected Proposals"
          value={counts.rejected}
          subtitle="Declined without stock change"
          icon={XCircle}
          tone="red"
          active={statusFilter === "REJECTED"}
          onClick={() =>
            setStatusFilter((prev) => (prev === "REJECTED" ? "ALL" : "REJECTED"))
          }
        />
      </div>

      {/* Analytics Charts */}
      <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Proposal Workflow Breakdown
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Transfer proposal counts by approval lifecycle status
            </p>
          </div>

          <div className="h-[260px] w-full min-w-0">
            <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
              <BarChart
                data={statusChartData}
                margin={{ top: 12, right: 20, left: 0, bottom: 8 }}
              >
                <ChartSvgDefs prefix="red-stat" />
                <CartesianGrid
                  strokeDasharray="3 3"
                  vertical={false}
                  stroke={chartTheme.gridColor}
                />
                <XAxis
                  dataKey="name"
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
                  content={<TransferChartTooltip />}
                  cursor={{ fill: chartTheme.cursorFill }}
                />
                <Bar
                  dataKey="value"
                  radius={[10, 10, 0, 0]}
                  maxBarSize={64}
                  isAnimationActive={!chartTheme.reducedMotion}
                  animationDuration={chartTheme.animDuration}
                  style={{ filter: "url(#red-stat-bar-shadow)" }}
                >
                  {statusChartData.map((entry) => (
                    <Cell
                      key={entry.name}
                      fill={`url(#red-stat-v-${resolveToneKey(entry.color)})`}
                    />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="mr-card min-w-0 rounded-2xl p-5 sm:p-6">
          <div className="mb-4">
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Proposed Transfer Volume by Medicine
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Top medicines scheduled for inter-facility rebalancing
            </p>
          </div>

          {medicineVolumeChartData.length > 0 ? (
            <div className="h-[260px] w-full min-w-0">
              <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
                <BarChart
                  data={medicineVolumeChartData}
                  layout="vertical"
                  margin={{ top: 4, right: 24, left: 10, bottom: 4 }}
                >
                  <ChartSvgDefs prefix="red-vol" />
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
                    content={<TransferChartTooltip />}
                    cursor={{ fill: chartTheme.cursorFill }}
                  />
                  <Bar
                    dataKey="units"
                    fill="url(#red-vol-h-cyan)"
                    radius={[0, 8, 8, 0]}
                    maxBarSize={22}
                    isAnimationActive={!chartTheme.reducedMotion}
                    animationDuration={chartTheme.animDuration}
                    style={{ filter: "url(#red-vol-bar-shadow)" }}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <div className="flex h-[260px] items-center justify-center rounded-xl border border-dashed border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-xs text-slate-400">
              No transfer volume data in this filter.
            </div>
          )}
        </div>
      </div>

      {/* Filter Bar */}
      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search proposal ID, medicine, batch, or facility..."
        pills={[
          { label: "All Proposals", value: "ALL", count: records.length },
          {
            label: "Pending Approval",
            value: "PENDING_APPROVAL",
            count: counts.pending,
          },
          { label: "Approved", value: "APPROVED", count: counts.approved },
          { label: "Rejected", value: "REJECTED", count: counts.rejected },
        ]}
        activePill={statusFilter}
        onPillChange={setStatusFilter}
        selects={
          facilities.length > 1
            ? [
                {
                  label: "Filter by donor or recipient facility",
                  value: facilityFilter,
                  onChange: setFacilityFilter,
                  options: [
                    { label: "All Facilities (Donor / Recipient)", value: "ALL" },
                    ...facilities.map((f) => ({ label: f, value: f })),
                  ],
                },
              ]
            : []
        }
        onExport={handleExport}
        exportDisabled={filteredRecords.length === 0}
      />

      {/* Proposals Table */}
      <DataTable
        title="Medicine Redistribution Proposals"
        subtitle={`${formatNumber(filteredRecords.length, 0)} simulated proposals displayed · Click any row for full rationale & AI explanation`}
        headerRight={
          <div className="hidden items-center gap-1.5 text-xs font-medium text-slate-500 dark:text-slate-400 sm:flex">
            <Truck size={15} className="text-blue-600 dark:text-cyan-400" />
            <span>Distance & expiry feasibility verified</span>
          </div>
        }
        columns={columns}
        data={filteredRecords}
        rowKey={(r, i) => r.proposal_id ?? r.transfer_id ?? r.id ?? i}
        onRowClick={(row) => setSelectedRecord(row)}
        minWidth="min-w-[1100px]"
      />

      {/* AI Explanation & Proposal Snapshot Drawer */}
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
            ? `${getFacility(selectedRecord, "donor")} → ${getFacility(
                selectedRecord,
                "recipient"
              )}`
            : ""
        }
        badge={
          selectedRecord && <StatusBadge status={getStatus(selectedRecord)} />
        }
        explainPayload={explainPayload}
        details={
          selectedRecord
            ? [
                {
                  label: "Proposal ID",
                  value:
                    selectedRecord.proposal_id ??
                    selectedRecord.transfer_id ??
                    "—",
                },
                {
                  label: "Proposed Quantity",
                  value: `${formatNumber(getProposedQty(selectedRecord))} units`,
                },
                {
                  label: "Donor Remaining Stock",
                  value:
                    selectedRecord.donor_remaining_stock != null
                      ? formatNumber(selectedRecord.donor_remaining_stock)
                      : "—",
                },
                {
                  label: "Recipient Days After",
                  value:
                    selectedRecord.recipient_days_after_transfer != null
                      ? `${formatNumber(
                          selectedRecord.recipient_days_after_transfer
                        )} days`
                      : "—",
                },
                {
                  label: "Distance / Transit",
                  value:
                    selectedRecord.distance_km != null
                      ? `${formatNumber(selectedRecord.distance_km)} km (${formatNumber(
                          selectedRecord.travel_time_hours
                        )} hrs)`
                      : "—",
                },
                {
                  label: "Batch Expiry",
                  value: `${formatDate(selectedRecord.expiry_date)} (${formatNumber(
                    selectedRecord.days_to_expiry,
                    0
                  )}d)`,
                },
                {
                  label: "Generated Date",
                  value: formatDate(selectedRecord.generated_date),
                },
                {
                  label: "Proposal Rationale",
                  value: selectedRecord.reason || "Surplus-shortage balancing",
                },
              ]
            : []
        }
      />
    </div>
  );
}
