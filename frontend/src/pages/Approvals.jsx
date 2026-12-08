import { useCallback, useEffect, useMemo, useState } from "react";
import { useOutletContext } from "react-router-dom";
import {
  RefreshCw,
  CheckCircle2,
  XCircle,
  Clock,
  Package,
  Building2,
  ArrowRight,
  Sparkles,
  ShieldAlert,
  Route,
  Info,
} from "lucide-react";

import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import { canApproveTransfers, isDemoUser } from "../utils/roles";
import PageHeader from "../components/ui/PageHeader";
import KpiCard from "../components/ui/KpiCard";
import StatusBadge from "../components/ui/StatusBadge";
import FilterBar from "../components/ui/FilterBar";
import DataTable from "../components/ui/DataTable";
import ConfirmModal from "../components/ui/ConfirmModal";
import AiExplainDrawer from "../components/ui/AiExplainDrawer";
import { ErrorBanner, PageSkeleton } from "../components/ui/Feedback";
import {
  exportToCsv,
  extractRecords,
  formatDate,
  formatNumber,
  getField,
} from "../utils/formatters";

function getProposalId(item) {
  return item?.proposal_id ?? item?.transfer_id ?? item?.id ?? null;
}

function getStatus(item) {
  return String(item?.status ?? "PENDING_APPROVAL").trim().toUpperCase();
}

function isPendingStatus(status) {
  return status === "PENDING_APPROVAL" || status === "PENDING";
}

function getProposedQty(item) {
  return Number(
    item?.proposed_quantity ?? item?.quantity ?? item?.transfer_quantity ?? 0
  );
}

function getExpiryFeasibility(item) {
  if (item?.expiry_feasibility) {
    return String(item.expiry_feasibility).trim().toUpperCase();
  }
  if (item?.days_to_expiry != null) {
    const days = Number(item.days_to_expiry);
    if (days <= 0) return "EXPIRED";
    if (days >= 7) return "FEASIBLE";
    return "WARNING";
  }
  return null;
}

export default function Approvals() {
  const { user } = useAuth();
  const outletContext = useOutletContext();
  const refreshShellCounts = outletContext?.refreshShellCounts;

  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [successMsg, setSuccessMsg] = useState("");

  const [search, setSearch] = useState("");
  const [facilityFilter, setFacilityFilter] = useState("ALL");

  const [modalState, setModalState] = useState({
    open: false,
    action: "approve", // "approve" | "reject"
    item: null,
  });
  const [submitting, setSubmitting] = useState(false);
  const [selectedRecord, setSelectedRecord] = useState(null);

  const demoMode = isDemoUser(user);
  const userCanApprove = canApproveTransfers(user);

  const loadPendingApprovals = useCallback(async () => {
    const response = await api.get("/api/transfers/pending");
    return extractRecords(response.data, ["transfers", "proposals"]);
  }, []);

  useEffect(() => {
    let active = true;

    loadPendingApprovals()
      .then((rows) => {
        if (!active) return;
        setRecords(rows);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err.response?.data?.detail || "Unable to load pending approvals."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadPendingApprovals]);

  const handleRefresh = async () => {
    try {
      setRefreshing(true);
      setError("");
      const rows = await loadPendingApprovals();
      setRecords(rows);
      refreshShellCounts?.();
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to load pending approvals."
      );
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  };

  const openDecisionModal = (item, action) => {
    setError("");
    setSuccessMsg("");
    setModalState({
      open: true,
      action,
      item,
    });
  };

  const closeDecisionModal = () => {
    if (submitting) return;
    setModalState({ open: false, action: "approve", item: null });
  };

  const handleModalConfirm = async (comments) => {
    const { item, action } = modalState;
    const proposalId = getProposalId(item);

    if (!proposalId) {
      setError("This proposal does not contain a valid ID.");
      closeDecisionModal();
      return;
    }

    try {
      setSubmitting(true);
      setError("");
      setSuccessMsg("");

      const endpoint = `/api/approvals/${encodeURIComponent(
        proposalId
      )}/${action}`;

      const payload =
        action === "reject"
          ? { comments }
          : comments
            ? { comments }
            : {};

      const response = await api.post(endpoint, payload);

      setSuccessMsg(
        response.data?.message ||
          `Transfer proposal ${proposalId} ${
            action === "approve" ? "approved" : "rejected"
          } successfully.`
      );

      setModalState({ open: false, action: "approve", item: null });
      const rows = await loadPendingApprovals();
      setRecords(rows);
      refreshShellCounts?.();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          `Unable to ${action} transfer proposal ${proposalId}.`
      );
      setModalState({ open: false, action: "approve", item: null });
    } finally {
      setSubmitting(false);
    }
  };

  const facilities = useMemo(() => {
    const set = new Set();
    records.forEach((r) => {
      const donor = getField(r, ["donor_facility_name", "donor_facility_id"], "");
      const recipient = getField(
        r,
        ["recipient_facility_name", "recipient_facility_id"],
        ""
      );
      if (donor) set.add(donor);
      if (recipient) set.add(recipient);
    });
    return Array.from(set).sort((a, b) => a.localeCompare(b));
  }, [records]);

  const metrics = useMemo(() => {
    const totalUnits = records.reduce((s, r) => s + getProposedQty(r), 0);
    const distances = records
      .map((r) => r.distance_km)
      .filter((d) => d !== null && d !== undefined && Number.isFinite(Number(d)))
      .map(Number);
    const avgDistance =
      distances.length > 0
        ? distances.reduce((a, b) => a + b, 0) / distances.length
        : 0;

    return {
      pendingCount: records.length,
      totalUnits,
      facilitiesCount: facilities.length,
      avgDistance,
    };
  }, [records, facilities]);

  const filteredRecords = useMemo(() => {
    const query = search.trim().toLowerCase();

    return records.filter((item) => {
      const donor = getField(
        item,
        ["donor_facility_name", "donor_facility_id"],
        ""
      );
      const recipient = getField(
        item,
        ["recipient_facility_name", "recipient_facility_id"],
        ""
      );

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
  }, [records, search, facilityFilter]);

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
              {getProposalId(r) || "—"}
              {r.batch_id ? ` · Batch ${r.batch_id}` : ""}
            </p>
          </div>
        ),
      },
      {
        key: "route",
        label: "Donor → Recipient",
        sortable: true,
        sortValue: (r) =>
          getField(r, ["donor_facility_name", "donor_facility_id"], ""),
        render: (r) => (
          <div className="min-w-[220px] space-y-1 text-xs">
            <div className="flex items-center gap-1.5">
              <span className="font-medium text-slate-700 dark:text-slate-300">
                {getField(r, ["donor_facility_name", "donor_facility_id"])}
              </span>
              <ArrowRight size={13} className="shrink-0 text-blue-500 dark:text-cyan-400" />
              <span className="font-semibold text-slate-900 dark:text-white">
                {getField(r, [
                  "recipient_facility_name",
                  "recipient_facility_id",
                ])}
              </span>
            </div>
            <p className="num-tabular text-[11px] text-slate-400">
              {r.distance_km != null
                ? `${formatNumber(r.distance_km)} km`
                : "Distance —"}
              {r.travel_time_hours != null
                ? ` · ${formatNumber(r.travel_time_hours)} hrs transit`
                : ""}
            </p>
          </div>
        ),
      },
      {
        key: "proposed_quantity",
        label: "Transfer Qty & Impact",
        sortable: true,
        sortValue: (r) => getProposedQty(r),
        render: (r) => (
          <div className="min-w-[165px] space-y-1">
            <p className="num-tabular text-sm font-bold text-blue-700 dark:text-cyan-300">
              {formatNumber(getProposedQty(r))} units
            </p>
            <p className="num-tabular text-[11px] text-slate-500 dark:text-slate-400">
              Donor left:{" "}
              <strong className="text-slate-700 dark:text-slate-200">
                {r.donor_remaining_stock != null
                  ? formatNumber(r.donor_remaining_stock)
                  : "—"}
              </strong>
              {" · "}
              Recipient:{" "}
              <strong className="text-slate-700 dark:text-slate-200">
                {r.recipient_days_after_transfer != null
                  ? `${formatNumber(r.recipient_days_after_transfer)}d`
                  : "—"}
              </strong>
            </p>
          </div>
        ),
      },
      {
        key: "days_to_expiry",
        label: "Expiry Feasibility",
        sortable: true,
        sortValue: (r) => Number(r.days_to_expiry ?? 99999),
        render: (r) => {
          const feasibility = getExpiryFeasibility(r);
          return (
            <div className="space-y-1">
              {feasibility ? (
                <StatusBadge status={feasibility} />
              ) : (
                <span className="text-xs text-slate-400">—</span>
              )}
              <p className="num-tabular text-[11px] text-slate-500 dark:text-slate-400">
                {r.days_to_expiry != null
                  ? `${formatNumber(r.days_to_expiry, 0)}d left`
                  : "—"}
                {r.expiry_date ? ` (${formatDate(r.expiry_date)})` : ""}
              </p>
            </div>
          );
        },
      },
      {
        key: "reason",
        label: "Transfer Rationale",
        render: (r) => (
          <p
            className="max-w-[220px] truncate text-xs text-slate-600 dark:text-slate-300"
            title={r.reason || ""}
          >
            {r.reason || "Surplus redistribution"}
          </p>
        ),
      },
      {
        key: "status",
        label: "Status",
        sortable: true,
        sortValue: (r) => getStatus(r),
        render: (r) => <StatusBadge status={getStatus(r)} />,
      },
      {
        key: "actions",
        label: "Decision",
        align: "right",
        render: (r) => {
          const status = getStatus(r);
          const pending = isPendingStatus(status);

          return (
            <div
              className="flex items-center justify-end gap-1.5"
              onClick={(e) => e.stopPropagation()}
            >
              <button
                type="button"
                onClick={() => setSelectedRecord(r)}
                title="Inspect & Explain with AI"
                className="inline-flex items-center gap-1 rounded-lg border border-blue-200 bg-blue-50/70 px-2.5 py-1.5 text-xs font-semibold text-blue-700 transition hover:bg-blue-100 dark:border-blue-400/30 dark:bg-blue-500/15 dark:text-cyan-300 dark:hover:bg-blue-500/25"
              >
                <Sparkles size={13} />
                <span>AI</span>
              </button>

              {pending && userCanApprove ? (
                <>
                  <button
                    type="button"
                    onClick={() => openDecisionModal(r, "approve")}
                    className="inline-flex items-center gap-1 rounded-lg bg-emerald-600 px-2.5 py-1.5 text-xs font-semibold text-white shadow-2xs transition hover:bg-emerald-700"
                  >
                    <CheckCircle2 size={13} />
                    <span>Approve</span>
                  </button>

                  <button
                    type="button"
                    onClick={() => openDecisionModal(r, "reject")}
                    className="inline-flex items-center gap-1 rounded-lg bg-red-600 px-2.5 py-1.5 text-xs font-semibold text-white shadow-2xs transition hover:bg-red-700"
                  >
                    <XCircle size={13} />
                    <span>Reject</span>
                  </button>
                </>
              ) : (
                <span className="rounded-lg bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-500 dark:bg-[#112748] dark:text-slate-400">
                  {pending ? "View Only" : "Processed"}
                </span>
              )}
            </div>
          );
        },
      },
    ],
    [userCanApprove]
  );

  const handleExport = () => {
    exportToCsv(
      "mediraksha-pending-approvals.csv",
      [
        { label: "Proposal ID", exportValue: (r) => getProposalId(r) ?? "" },
        {
          label: "Medicine",
          exportValue: (r) => r.medicine_name ?? r.medicine_id,
        },
        { label: "Batch ID", exportValue: (r) => r.batch_id ?? "" },
        {
          label: "Donor Facility",
          exportValue: (r) => r.donor_facility_name ?? r.donor_facility_id,
        },
        {
          label: "Recipient Facility",
          exportValue: (r) =>
            r.recipient_facility_name ?? r.recipient_facility_id,
        },
        { label: "Proposed Quantity", exportValue: (r) => getProposedQty(r) },
        {
          label: "Donor Remaining Stock",
          exportValue: (r) => r.donor_remaining_stock ?? "",
        },
        {
          label: "Recipient Days After Transfer",
          exportValue: (r) => r.recipient_days_after_transfer ?? "",
        },
        { label: "Distance (km)", exportValue: (r) => r.distance_km ?? "" },
        { label: "Days to Expiry", exportValue: (r) => r.days_to_expiry ?? "" },
        { label: "Reason", exportValue: (r) => r.reason ?? "" },
        { label: "Status", exportValue: (r) => getStatus(r) },
      ],
      filteredRecords
    );
  };

  const explainPayload = useMemo(() => {
    const pid = getProposalId(selectedRecord);
    if (!pid) return null;
    return {
      category: "transfer",
      proposal_id: String(pid),
    };
  }, [selectedRecord]);

  if (loading) {
    return <PageSkeleton cards={4} rows={6} />;
  }

  return (
    <div className="space-y-6">
      <PageHeader
        badge="District Decision Queue"
        title="Transfer Approvals"
        subtitle="Authorize or reject simulated inter-facility medicine transfer proposals with atomic inventory updates."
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

      {/* RBAC / Demo Mode Read-only Notice */}
      {!userCanApprove && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50/80 p-4 dark:border-amber-400/25 dark:bg-amber-500/10">
          <ShieldAlert size={18} className="mt-0.5 shrink-0 text-amber-600 dark:text-amber-300" />
          <div className="text-xs leading-relaxed text-amber-900 dark:text-amber-100">
            {demoMode ? (
              <>
                <span className="font-bold">Demo Mode (Read-Only):</span>{" "}
                Transfer approval and rejection actions are disabled in the
                recruiter demonstration environment to preserve simulated
                inventory data.
              </>
            ) : (
              <>
                <span className="font-bold">View-Only Role Permissions:</span>{" "}
                Your account can inspect pending proposals involving your
                assigned facility, while final approval or rejection requires{" "}
                <strong>District Administrator</strong> or{" "}
                <strong>District Pharmacist</strong> authorization.
              </>
            )}
          </div>
        </div>
      )}

      {/* Alerts */}
      {error && (
        <ErrorBanner
          title="Action / Load Error"
          message={error}
          onRetry={handleRefresh}
        />
      )}

      {successMsg && (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm font-medium text-emerald-800 shadow-2xs dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
        >
          <div className="flex items-center gap-2.5">
            <CheckCircle2 size={18} className="shrink-0 text-emerald-600 dark:text-emerald-300" />
            <span>{successMsg}</span>
          </div>
          <button
            type="button"
            onClick={() => setSuccessMsg("")}
            className="text-xs font-semibold text-emerald-700 hover:underline dark:text-emerald-300"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Pending Approvals"
          value={metrics.pendingCount}
          subtitle="Proposals awaiting action"
          icon={Clock}
          tone="amber"
        />
        <KpiCard
          title="Total Units Queued"
          value={metrics.totalUnits}
          subtitle="Aggregate proposed transfer stock"
          suffix="units"
          icon={Package}
          tone="blue"
        />
        <KpiCard
          title="Facilities Involved"
          value={metrics.facilitiesCount}
          subtitle="Unique donor & recipient sites"
          icon={Building2}
          tone="navy"
        />
        <KpiCard
          title="Avg Route Distance"
          value={metrics.avgDistance}
          subtitle="Mean inter-facility haul"
          suffix="km"
          icon={Route}
          tone="emerald"
        />
      </div>

      {/* Filter Bar */}
      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search proposal ID, medicine, facility, or rationale..."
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

      {/* Decision Queue Table */}
      <DataTable
        title="Pending Transfer Approval Queue"
        subtitle={`${formatNumber(filteredRecords.length, 0)} proposals awaiting review · Click a row for full rationale & AI explanation`}
        columns={columns}
        data={filteredRecords}
        rowKey={(r, i) => getProposalId(r) ?? i}
        onRowClick={(row) => setSelectedRecord(row)}
        emptyTitle="Approval queue is clear"
        emptyDescription="There are currently no pending transfer proposals awaiting decision."
        minWidth="min-w-[1120px]"
      />

      {/* Workflow Note */}
      <div className="flex items-start gap-3 rounded-2xl border border-blue-200/80 bg-blue-50/70 p-4 dark:border-blue-400/25 dark:bg-blue-500/10">
        <Info size={18} className="mt-0.5 shrink-0 text-blue-600 dark:text-cyan-400" />
        <div className="text-xs leading-relaxed text-blue-900 dark:text-blue-100">
          <span className="font-bold">Atomic Approval Workflow:</span> Approving
          a proposal locks the donor batch, validates reserve constraints and
          expiry dates, updates simulated donor/recipient inventory, and
          recomputes district intelligence. Rejecting records the audit reason
          without modifying stock levels.
        </div>
      </div>

      {/* Approve / Reject Modal */}
      <ConfirmModal
        open={modalState.open}
        onClose={closeDecisionModal}
        onConfirm={handleModalConfirm}
        loading={submitting}
        tone={modalState.action === "reject" ? "danger" : "primary"}
        title={
          modalState.action === "approve"
            ? "Approve Transfer Proposal"
            : "Reject Transfer Proposal"
        }
        description={
          modalState.item
            ? `Proposal ${getProposalId(modalState.item)} · ${getField(
                modalState.item,
                ["medicine_name", "medicine_id"]
              )}`
            : ""
        }
        confirmLabel={
          modalState.action === "approve"
            ? "Confirm Approval"
            : "Confirm Rejection"
        }
        showCommentField
        commentRequired={modalState.action === "reject"}
        minCommentLength={2}
        commentLabel={
          modalState.action === "reject"
            ? "Rejection Reason (Required)"
            : "Approval Notes"
        }
        commentPlaceholder={
          modalState.action === "reject"
            ? "Provide a clear reason for rejecting this transfer (min 2 characters)..."
            : "Optional notes for audit history..."
        }
      >
        {modalState.item && (
          <div className="mr-card-subtle space-y-2 rounded-xl p-3.5 text-xs">
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-500 dark:text-slate-400">Route</span>
              <span className="font-semibold text-slate-900 dark:text-white">
                {getField(modalState.item, [
                  "donor_facility_name",
                  "donor_facility_id",
                ])}{" "}
                →{" "}
                {getField(modalState.item, [
                  "recipient_facility_name",
                  "recipient_facility_id",
                ])}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-500 dark:text-slate-400">Transfer Quantity</span>
              <span className="num-tabular font-bold text-blue-700 dark:text-cyan-300">
                {formatNumber(getProposedQty(modalState.item))} units
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-500 dark:text-slate-400">Donor Stock Remaining</span>
              <span className="num-tabular font-semibold text-slate-800 dark:text-slate-200">
                {modalState.item.donor_remaining_stock != null
                  ? formatNumber(modalState.item.donor_remaining_stock)
                  : "—"}
              </span>
            </div>
            <div className="flex items-center justify-between gap-2">
              <span className="text-slate-500 dark:text-slate-400">Recipient Coverage After</span>
              <span className="num-tabular font-semibold text-slate-800 dark:text-slate-200">
                {modalState.item.recipient_days_after_transfer != null
                  ? `${formatNumber(
                      modalState.item.recipient_days_after_transfer
                    )} days`
                  : "—"}
              </span>
            </div>
          </div>
        )}
      </ConfirmModal>

      {/* AI Explanation & Detail Drawer */}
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
            ? `${getField(selectedRecord, [
                "donor_facility_name",
                "donor_facility_id",
              ])} → ${getField(selectedRecord, [
                "recipient_facility_name",
                "recipient_facility_id",
              ])}`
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
                  value: getProposalId(selectedRecord) ?? "—",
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
                  label: "Recipient Coverage After",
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
                  label: "Reason",
                  value: selectedRecord.reason || "Surplus redistribution",
                },
                {
                  label: "Batch ID",
                  value: selectedRecord.batch_id || "—",
                },
              ]
            : []
        }
      />
    </div>
  );
}
