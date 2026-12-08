import { useCallback, useEffect, useMemo, useState } from "react";
import { useOutletContext } from "react-router-dom";
import {
  Bell,
  RefreshCw,
  Check,
  CheckCheck,
  AlertTriangle,
  Info,
  AlertCircle,
  Sparkles,
  Building2,
  Pill,
  Radio,
  Clock,
  ShieldAlert,
} from "lucide-react";

import api from "../services/api";
import { useAuth } from "../context/AuthContext";
import {
  canGenerateNotifications,
  canManageNotifications,
  isDemoUser,
} from "../utils/roles";
import PageHeader from "../components/ui/PageHeader";
import KpiCard from "../components/ui/KpiCard";
import StatusBadge from "../components/ui/StatusBadge";
import FilterBar from "../components/ui/FilterBar";
import { ErrorBanner, PageSkeleton } from "../components/ui/Feedback";
import { formatDateTime, formatNumber } from "../utils/formatters";

const SEVERITY_META = {
  CRITICAL: {
    icon: AlertCircle,
    iconBox:
      "bg-red-50 text-red-600 ring-1 ring-red-200 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-400/30",
    borderAccent: "border-l-4 border-l-red-500",
  },
  WARNING: {
    icon: AlertTriangle,
    iconBox:
      "bg-amber-50 text-amber-600 ring-1 ring-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/30",
    borderAccent: "border-l-4 border-l-amber-500",
  },
  INFO: {
    icon: Info,
    iconBox:
      "bg-blue-50 text-blue-600 ring-1 ring-blue-200 dark:bg-blue-500/15 dark:text-cyan-300 dark:ring-blue-400/30",
    borderAccent: "border-l-4 border-l-blue-500",
  },
};

export default function Notifications() {
  const { user } = useAuth();
  const outletContext = useOutletContext();
  const refreshShellCounts = outletContext?.refreshShellCounts;

  const [notifications, setNotifications] = useState([]);
  const [summary, setSummary] = useState({
    total_notifications: 0,
    unread_notifications: 0,
    critical_unread: 0,
    warning_unread: 0,
    info_unread: 0,
  });

  const [filter, setFilter] = useState("ALL");
  const [search, setSearch] = useState("");
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [markingId, setMarkingId] = useState(null);
  const [markingAll, setMarkingAll] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const demoMode = isDemoUser(user);
  const userCanGenerate = canGenerateNotifications(user);
  const userCanManage = canManageNotifications(user);

  const fetchNotificationsData = useCallback(async () => {
    const [notificationResponse, summaryResponse] = await Promise.all([
      api.get("/api/notifications/", { params: { limit: 500 } }),
      api.get("/api/notifications/summary"),
    ]);

    return {
      list: notificationResponse.data?.data || [],
      summaryData: summaryResponse.data || {
        total_notifications: 0,
        unread_notifications: 0,
        critical_unread: 0,
        warning_unread: 0,
        info_unread: 0,
      },
    };
  }, []);

  useEffect(() => {
    let active = true;

    fetchNotificationsData()
      .then(({ list, summaryData }) => {
        if (!active) return;
        setNotifications(list);
        setSummary(summaryData);
        setError("");
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err.response?.data?.detail ||
            "Unable to load notifications. Please try again."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [fetchNotificationsData]);

  const reloadAll = async () => {
    const { list, summaryData } = await fetchNotificationsData();
    setNotifications(list);
    setSummary(summaryData);
    refreshShellCounts?.();
  };

  const handleRefresh = async () => {
    try {
      setRefreshing(true);
      setError("");
      await reloadAll();
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to load notifications. Please try again."
      );
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  };

  const handleGenerateAlerts = async () => {
    if (!userCanGenerate || generating) return;
    try {
      setGenerating(true);
      setError("");
      setSuccess("");

      const response = await api.post("/api/notifications/generate");

      setSuccess(
        response.data?.message || "Notification generation completed."
      );

      await reloadAll();
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to generate notifications."
      );
    } finally {
      setGenerating(false);
    }
  };

  const handleMarkAsRead = async (id) => {
    if (!userCanManage) return;
    try {
      setMarkingId(id);
      setError("");
      await api.patch(`/api/notifications/${id}/read`);
      await reloadAll();
    } catch (err) {
      setError(
        err.response?.data?.detail || "Unable to update notification status."
      );
    } finally {
      setMarkingId(null);
    }
  };

  const handleMarkAllAsRead = async () => {
    if (!userCanManage) return;
    try {
      setMarkingAll(true);
      setError("");
      setSuccess("");
      const res = await api.patch("/api/notifications/read-all");
      await reloadAll();
      setSuccess(
        res.data?.message || "All accessible notifications marked as read."
      );
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          "Unable to mark all notifications as read."
      );
    } finally {
      setMarkingAll(false);
    }
  };

  const filterCounts = useMemo(() => {
    const critical = notifications.filter(
      (n) => String(n.severity).toUpperCase() === "CRITICAL"
    ).length;
    const warning = notifications.filter(
      (n) => String(n.severity).toUpperCase() === "WARNING"
    ).length;
    const info = notifications.filter(
      (n) => String(n.severity).toUpperCase() === "INFO"
    ).length;
    const unread = notifications.filter((n) => !n.is_read).length;

    return {
      all: notifications.length,
      unread,
      critical,
      warning,
      info,
    };
  }, [notifications]);

  const filteredNotifications = useMemo(() => {
    const query = search.trim().toLowerCase();

    return notifications.filter((notification) => {
      const severity = String(notification.severity || "INFO").toUpperCase();

      if (filter === "UNREAD" && notification.is_read) return false;
      if (
        ["CRITICAL", "WARNING", "INFO"].includes(filter) &&
        severity !== filter
      ) {
        return false;
      }

      if (!query) return true;

      return [
        notification.title,
        notification.message,
        notification.facility_id,
        notification.medicine_id,
        notification.severity,
        notification.channel,
      ]
        .filter(Boolean)
        .some((v) => String(v).toLowerCase().includes(query));
    });
  }, [notifications, filter, search]);

  if (loading) {
    return <PageSkeleton cards={4} rows={6} />;
  }

  if (error && notifications.length === 0) {
    return (
      <ErrorBanner
        title="Unable to Load Notifications"
        message={error}
        onRetry={handleRefresh}
      />
    );
  }

  return (
    <div className="space-y-6">
      <PageHeader
        title="Notifications & Alert Center"
        subtitle="Monitor critical supply-chain alerts, expiry warnings, and operational updates."
        actions={
          <>
            {userCanManage && (
              <button
                type="button"
                onClick={handleMarkAllAsRead}
                disabled={
                  markingAll ||
                  refreshing ||
                  Number(summary.unread_notifications ?? 0) === 0
                }
                className="mr-btn-secondary inline-flex items-center gap-2 rounded-xl px-4 py-2.5 text-sm font-semibold disabled:opacity-45"
              >
                <CheckCheck
                  size={15}
                  className={markingAll ? "animate-pulse" : ""}
                />
                <span>{markingAll ? "Marking..." : "Mark All Read"}</span>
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

            {userCanGenerate && (
              <button
                type="button"
                onClick={handleGenerateAlerts}
                disabled={generating}
                className="inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white shadow-xs transition hover:bg-blue-700 disabled:opacity-55"
              >
                <Sparkles
                  size={15}
                  className={generating ? "animate-spin" : ""}
                />
                <span>{generating ? "Generating..." : "Generate Alerts"}</span>
              </button>
            )}
          </>
        }
      />

      {demoMode && (
        <div className="flex items-start gap-3 rounded-2xl border border-amber-200 bg-amber-50/80 p-4 dark:border-amber-400/25 dark:bg-amber-500/10">
          <ShieldAlert size={18} className="mt-0.5 shrink-0 text-amber-600 dark:text-amber-300" />
          <div className="text-xs leading-relaxed text-amber-900 dark:text-amber-100">
            <span className="font-bold">Demo Mode (Read-Only):</span>{" "}
            Notification alert generation and read-status updates are disabled
            in the recruiter demonstration environment.
          </div>
        </div>
      )}

      {error && (
        <ErrorBanner
          title="Notification Error"
          message={error}
          onRetry={handleRefresh}
        />
      )}

      {success && (
        <div
          role="status"
          className="flex items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50 p-4 text-sm font-medium text-emerald-800 shadow-2xs dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
        >
          <div className="flex items-center gap-2.5">
            <Check size={17} className="shrink-0 text-emerald-600 dark:text-emerald-300" />
            <span>{success}</span>
          </div>
          <button
            type="button"
            onClick={() => setSuccess("")}
            className="text-xs font-semibold text-emerald-700 hover:underline dark:text-emerald-300"
          >
            Dismiss
          </button>
        </div>
      )}

      {/* KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        <KpiCard
          title="Total Notifications"
          value={summary.total_notifications ?? 0}
          subtitle="All accessible alerts"
          icon={Bell}
          tone="navy"
          active={filter === "ALL"}
          onClick={() => setFilter("ALL")}
        />
        <KpiCard
          title="Unread Alerts"
          value={summary.unread_notifications ?? 0}
          subtitle="Requiring review"
          icon={AlertTriangle}
          tone="blue"
          active={filter === "UNREAD"}
          onClick={() =>
            setFilter((prev) => (prev === "UNREAD" ? "ALL" : "UNREAD"))
          }
        />
        <KpiCard
          title="Critical Unread"
          value={summary.critical_unread ?? 0}
          subtitle="Urgent stockout or expiry alerts"
          icon={AlertCircle}
          tone="red"
          active={filter === "CRITICAL"}
          onClick={() =>
            setFilter((prev) => (prev === "CRITICAL" ? "ALL" : "CRITICAL"))
          }
        />
        <KpiCard
          title="Warning Unread"
          value={summary.warning_unread ?? 0}
          subtitle="Near-threshold alerts"
          icon={AlertTriangle}
          tone="amber"
          active={filter === "WARNING"}
          onClick={() =>
            setFilter((prev) => (prev === "WARNING" ? "ALL" : "WARNING"))
          }
        />
      </div>

      {/* Filters */}
      <FilterBar
        search={search}
        onSearchChange={setSearch}
        searchPlaceholder="Search alerts by title, message, facility, or medicine..."
        pills={[
          { label: "All", value: "ALL", count: filterCounts.all },
          { label: "Unread", value: "UNREAD", count: filterCounts.unread },
          { label: "Critical", value: "CRITICAL", count: filterCounts.critical },
          { label: "Warning", value: "WARNING", count: filterCounts.warning },
          { label: "Info", value: "INFO", count: filterCounts.info },
        ]}
        activePill={filter}
        onPillChange={setFilter}
      />

      {/* Alert Feed */}
      <div className="mr-card overflow-hidden rounded-2xl">
        <div className="flex flex-wrap items-center justify-between gap-3 border-b border-[var(--mr-border)] px-5 py-4">
          <div>
            <h2 className="text-base font-bold text-slate-900 dark:text-white">
              Alert Feed
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              {formatNumber(filteredNotifications.length, 0)} notifications
              displayed
            </p>
          </div>
          {summary.info_unread !== undefined && (
            <span className="num-tabular rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-600 dark:bg-[#112748] dark:text-slate-300">
              {formatNumber(summary.info_unread, 0)} unread info alerts
            </span>
          )}
        </div>

        {filteredNotifications.length === 0 ? (
          <div className="px-6 py-16 text-center">
            <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400 dark:bg-[#112748]">
              <Bell size={22} />
            </div>
            <p className="mt-3 text-sm font-semibold text-slate-800 dark:text-white">
              No notifications found
            </p>
            <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
              There are no alerts matching your current filter or search query.
            </p>
          </div>
        ) : (
          <div className="divide-y divide-[var(--mr-border)]">
            {filteredNotifications.map((notification) => {
              const severity = String(
                notification.severity || "INFO"
              ).toUpperCase();
              const meta = SEVERITY_META[severity] || SEVERITY_META.INFO;
              const Icon = meta.icon;
              const isMarking = markingId === notification.id;

              return (
                <div
                  key={notification.id}
                  className={`flex flex-col gap-4 p-5 transition-colors sm:flex-row sm:items-start ${
                    meta.borderAccent
                  } ${
                    !notification.is_read
                      ? "bg-blue-50/40 hover:bg-blue-50/60 dark:bg-blue-500/10 dark:hover:bg-blue-500/15"
                      : "hover:bg-slate-50/80 dark:hover:bg-white/[0.03]"
                  }`}
                >
                  <div
                    className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${meta.iconBox}`}
                  >
                    <Icon size={19} />
                  </div>

                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <h3
                        className={`text-sm ${
                          !notification.is_read
                            ? "font-bold text-slate-900 dark:text-white"
                            : "font-semibold text-slate-800 dark:text-slate-200"
                        }`}
                      >
                        {notification.title}
                      </h3>

                      <StatusBadge status={severity} />

                      {!notification.is_read && (
                        <span className="inline-flex items-center gap-1 rounded-full bg-blue-600 px-2 py-0.5 text-[10px] font-bold text-white">
                          NEW
                        </span>
                      )}
                    </div>

                    <p className="mt-2 whitespace-pre-wrap text-sm leading-relaxed text-slate-600 dark:text-slate-300">
                      {notification.message}
                    </p>

                    <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-slate-400">
                      <span className="inline-flex items-center gap-1.5">
                        <Clock size={12} />
                        <span className="num-tabular">
                          {formatDateTime(notification.created_at)}
                        </span>
                      </span>

                      {notification.facility_id && (
                        <span className="inline-flex items-center gap-1 text-slate-500 dark:text-slate-300">
                          <Building2 size={12} className="text-slate-400" />
                          Facility: {notification.facility_id}
                        </span>
                      )}

                      {notification.medicine_id && (
                        <span className="inline-flex items-center gap-1 text-slate-500 dark:text-slate-300">
                          <Pill size={12} className="text-slate-400" />
                          Medicine: {notification.medicine_id}
                        </span>
                      )}

                      {notification.channel && (
                        <span className="inline-flex items-center gap-1">
                          <Radio size={12} />
                          {notification.channel}
                        </span>
                      )}
                    </div>
                  </div>

                  <div className="flex shrink-0 items-center self-start">
                    {!notification.is_read ? (
                      userCanManage ? (
                        <button
                          type="button"
                          disabled={isMarking || markingAll}
                          onClick={() => handleMarkAsRead(notification.id)}
                          className="mr-btn-secondary inline-flex items-center gap-1.5 rounded-xl px-3 py-2 text-xs font-semibold disabled:opacity-50"
                        >
                          {isMarking ? (
                            <RefreshCw size={13} className="animate-spin" />
                          ) : (
                            <Check size={14} />
                          )}
                          <span>{isMarking ? "Saving..." : "Mark Read"}</span>
                        </button>
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-500 dark:bg-[#112748] dark:text-slate-400">
                          Read-Only
                        </span>
                      )
                    ) : (
                      <span className="inline-flex items-center gap-1 rounded-lg bg-slate-100 px-2.5 py-1 text-[11px] font-medium text-slate-500 dark:bg-[#112748] dark:text-slate-400">
                        <CheckCheck size={13} />
                        Read
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
