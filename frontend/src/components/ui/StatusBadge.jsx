const STATUS_STYLES = {
  CRITICAL:
    "bg-red-50 text-red-700 ring-1 ring-red-200 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-400/30",
  HIGH: "bg-red-50 text-red-700 ring-1 ring-red-200 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-400/30",
  URGENT:
    "bg-red-50 text-red-700 ring-1 ring-red-200 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-400/30",
  REORDER_NOW:
    "bg-red-50 text-red-700 ring-1 ring-red-200 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-400/30",
  REJECTED:
    "bg-red-50 text-red-700 ring-1 ring-red-200 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-400/30",
  EXPIRED:
    "bg-red-50 text-red-700 ring-1 ring-red-200 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-400/30",

  WARNING:
    "bg-amber-50 text-amber-700 ring-1 ring-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/30",
  MEDIUM:
    "bg-amber-50 text-amber-700 ring-1 ring-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/30",
  MONITOR:
    "bg-amber-50 text-amber-700 ring-1 ring-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/30",
  PENDING:
    "bg-amber-50 text-amber-700 ring-1 ring-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/30",
  PENDING_APPROVAL:
    "bg-amber-50 text-amber-700 ring-1 ring-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/30",
  EXPIRING_SOON:
    "bg-amber-50 text-amber-700 ring-1 ring-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/30",

  SAFE: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-400/30",
  LOW: "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-400/30",
  APPROVED:
    "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-400/30",
  STOCK_SUFFICIENT:
    "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-400/30",
  HEALTHY:
    "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-400/30",
  FEASIBLE:
    "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-400/30",

  INFO: "bg-blue-50 text-blue-700 ring-1 ring-blue-200 dark:bg-blue-500/15 dark:text-cyan-300 dark:ring-blue-400/30",
  COMPLETED:
    "bg-blue-50 text-blue-700 ring-1 ring-blue-200 dark:bg-blue-500/15 dark:text-cyan-300 dark:ring-blue-400/30",
  NORMAL:
    "bg-blue-50 text-blue-700 ring-1 ring-blue-200 dark:bg-blue-500/15 dark:text-cyan-300 dark:ring-blue-400/30",

  NO_DEMAND:
    "bg-slate-100 text-slate-600 ring-1 ring-slate-200 dark:bg-slate-500/15 dark:text-slate-300 dark:ring-slate-400/25",
  CANCELLED:
    "bg-slate-100 text-slate-600 ring-1 ring-slate-200 dark:bg-slate-500/15 dark:text-slate-300 dark:ring-slate-400/25",
  UNKNOWN:
    "bg-slate-100 text-slate-600 ring-1 ring-slate-200 dark:bg-slate-500/15 dark:text-slate-300 dark:ring-slate-400/25",
};

const DOT_STYLES = {
  CRITICAL: "bg-red-500 dark:bg-red-400",
  HIGH: "bg-red-500 dark:bg-red-400",
  URGENT: "bg-red-500 dark:bg-red-400",
  REORDER_NOW: "bg-red-500 dark:bg-red-400",
  REJECTED: "bg-red-500 dark:bg-red-400",
  EXPIRED: "bg-red-500 dark:bg-red-400",
  WARNING: "bg-amber-500 dark:bg-amber-400",
  MEDIUM: "bg-amber-500 dark:bg-amber-400",
  MONITOR: "bg-amber-500 dark:bg-amber-400",
  PENDING: "bg-amber-500 dark:bg-amber-400",
  PENDING_APPROVAL: "bg-amber-500 dark:bg-amber-400",
  EXPIRING_SOON: "bg-amber-500 dark:bg-amber-400",
  SAFE: "bg-emerald-500 dark:bg-emerald-400",
  LOW: "bg-emerald-500 dark:bg-emerald-400",
  APPROVED: "bg-emerald-500 dark:bg-emerald-400",
  STOCK_SUFFICIENT: "bg-emerald-500 dark:bg-emerald-400",
  HEALTHY: "bg-emerald-500 dark:bg-emerald-400",
  FEASIBLE: "bg-emerald-500 dark:bg-emerald-400",
  INFO: "bg-blue-500 dark:bg-cyan-400",
  COMPLETED: "bg-blue-500 dark:bg-cyan-400",
  NORMAL: "bg-blue-500 dark:bg-cyan-400",
};

function formatBadgeText(raw) {
  return String(raw || "UNKNOWN")
    .replace(/_/g, " ")
    .toLowerCase()
    .replace(/\b\w/g, (c) => c.toUpperCase());
}

/**
 * Semantic status/risk pill aligned to backend enum values.
 */
export default function StatusBadge({ status, label, dot = true }) {
  const normalized = String(status || "UNKNOWN")
    .trim()
    .toUpperCase()
    .replace(/\s+/g, "_");

  const style = STATUS_STYLES[normalized] || STATUS_STYLES.UNKNOWN;
  const dotColor = DOT_STYLES[normalized] || "bg-slate-400";

  return (
    <span
      className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded-full px-2.5 py-1 text-xs font-semibold ${style}`}
    >
      {dot && <span className={`h-1.5 w-1.5 rounded-full ${dotColor}`} />}
      {label || formatBadgeText(normalized)}
    </span>
  );
}
