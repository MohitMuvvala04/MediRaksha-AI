import { Suspense, useCallback, useEffect, useState } from "react";
import { Outlet } from "react-router-dom";
import Sidebar from "./Sidebar";
import Topbar from "./Topbar";
import { PageSkeleton } from "../ui/Feedback";
import api from "../../services/api";
import { useAuth } from "../../context/AuthContext";
import { CLINICAL_SUPPLY_ROLES, hasRole } from "../../utils/roles";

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
  const { user } = useAuth();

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
