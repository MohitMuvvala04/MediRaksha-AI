import { Suspense, useCallback, useEffect, useState } from "react";
import { Outlet, useNavigate } from "react-router-dom";
import { Eye, LogOut, ShieldCheck } from "lucide-react";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";
import { PageSkeleton } from "../ui/Feedback";
import api from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { CLINICAL_SUPPLY_ROLES, hasRole, isDemoUser } from "../../utils/roles";
import { formatRoleLabel } from "../../utils/formatters";

async function fetchShellBadgeCounts(user) {
  if (!user) {
    return {
      unreadNotifications: 0,
      criticalNotifications: 0,
      pendingApprovals: 0,
    };
  }

  const requests = [
    api.get("/api/notifications/summary").catch(() => null),
  ];

  if (hasRole(user, CLINICAL_SUPPLY_ROLES)) {
    requests.push(api.get("/api/transfers/summary").catch(() => null));
  }

  const [notifRes, transferRes] = await Promise.all(requests);

  return {
    unreadNotifications: Number(notifRes?.data?.unread_notifications ?? 0),
    criticalNotifications: Number(notifRes?.data?.critical_unread ?? 0),
    pendingApprovals: Number(
      transferRes?.data?.summary?.pending_proposals ?? 0
    ),
  };
}

export default function DashboardLayout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const demoActive = isDemoUser(user);

  const [collapsed, setCollapsed] = useState(() => {
    try {
      return localStorage.getItem("mr_sidebar_collapsed") === "true";
    } catch {
      return false;
    }
  });

  const [mobileOpen, setMobileOpen] = useState(false);
  const [badgeCounts, setBadgeCounts] = useState({
    unreadNotifications: 0,
    criticalNotifications: 0,
    pendingApprovals: 0,
  });

  const toggleCollapsed = () => {
    setCollapsed((prev) => {
      const next = !prev;
      try {
        localStorage.setItem("mr_sidebar_collapsed", String(next));
      } catch {
        // ignore storage restrictions
      }
      return next;
    });
  };

  const closeMobile = useCallback(() => setMobileOpen(false), []);

  const refreshShellCounts = useCallback(async () => {
    const counts = await fetchShellBadgeCounts(user);
    setBadgeCounts(counts);
  }, [user]);

  useEffect(() => {
    let active = true;

    fetchShellBadgeCounts(user).then((counts) => {
      if (active) setBadgeCounts(counts);
    });

    return () => {
      active = false;
    };
  }, [user]);

  return (
    <div
      className="flex h-screen w-full overflow-hidden transition-colors duration-200"
      style={{ backgroundColor: "var(--mr-bg)" }}
    >
      {/* Collapsible & Mobile-Responsive Sidebar */}
      <Sidebar
        collapsed={collapsed}
        onToggleCollapse={toggleCollapsed}
        mobileOpen={mobileOpen}
        onCloseMobile={closeMobile}
        badgeCounts={badgeCounts}
      />

      {/* Main Application Area */}
      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <Topbar
          collapsed={collapsed}
          onToggleCollapse={toggleCollapsed}
          onOpenMobile={() => setMobileOpen(true)}
          badgeCounts={badgeCounts}
        />

        {demoActive && (
          <div
            role="status"
            aria-label="Demonstration mode notice"
            className="flex flex-wrap items-center justify-between gap-2 border-b border-amber-200/90 bg-amber-50/90 px-4 py-2 text-xs text-amber-950 transition-colors dark:border-amber-400/25 dark:bg-amber-500/10 dark:text-amber-100 sm:px-6 lg:px-8"
          >
            <div className="flex flex-wrap items-center gap-x-2.5 gap-y-1">
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-600 px-2 py-0.5 text-[10px] font-bold uppercase tracking-wider text-white dark:bg-amber-500 dark:text-slate-950">
                <Eye size={11} />
                DEMO MODE
              </span>
              <span className="inline-flex items-center gap-1 font-semibold text-amber-900 dark:text-amber-200">
                <ShieldCheck size={13} />
                {formatRoleLabel(user?.role)}
                {user?.facility_id ? ` (${user.facility_id})` : ""}
              </span>
              <span className="hidden text-amber-400 sm:inline">•</span>
              <span className="text-amber-900/90 dark:text-amber-100/90">
                You are exploring a demonstration environment with simulated
                healthcare data.
              </span>
            </div>

            <button
              type="button"
              onClick={() => {
                logout();
                navigate("/login");
              }}
              className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-amber-300 bg-white/80 px-2.5 py-1 text-[11px] font-semibold text-amber-900 transition hover:bg-amber-100 dark:border-amber-400/35 dark:bg-amber-500/15 dark:text-amber-100 dark:hover:bg-amber-500/25"
            >
              <LogOut size={12} />
              <span>Exit Demo</span>
            </button>
          </div>
        )}

        {/* Scrollable Workspace */}
        <main
          className="min-h-0 flex-1 overflow-x-hidden overflow-y-auto scroll-smooth transition-colors duration-200"
          style={{ backgroundColor: "var(--mr-bg)" }}
        >
          <div className="animate-mr-fade mx-auto w-full max-w-[1680px] p-4 sm:p-6 lg:p-8">
            <Suspense fallback={<PageSkeleton cards={4} rows={6} />}>
              <Outlet context={{ refreshShellCounts, badgeCounts }} />
            </Suspense>
          </div>

          <footer className="border-t border-[var(--mr-border)] bg-[var(--mr-surface)] px-6 py-4 text-center transition-colors duration-200">
            <p className="text-xs font-medium text-slate-600 dark:text-slate-300">
              MediRaksha AI · Enterprise Healthcare Supply-Chain Intelligence
            </p>
            <p className="mt-0.5 text-[11px] text-slate-400 dark:text-slate-500">
              Vijayawada / NTR District · Decision-Support Platform
            </p>
          </footer>
        </main>
      </div>
    </div>
  );
}
