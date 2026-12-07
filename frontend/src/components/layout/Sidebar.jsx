import { useEffect } from "react";
import { NavLink, useLocation } from "react-router-dom";
import {
  LayoutDashboard,
  Package,
  AlertTriangle,
  Clock,
  Truck,
  ClipboardCheck,
  ShoppingCart,
  TrendingUp,
  MessageSquare,
  Bell,
  ShieldCheck,
  MapPin,
  Activity,
  ChevronsLeft,
  ChevronsRight,
  X,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import {
  ALL_ROLES,
  CLINICAL_SUPPLY_ROLES,
  hasRole,
} from "../../utils/roles";

const NAV_SECTIONS = [
  {
    label: "Intelligence",
    items: [
      {
        name: "Dashboard",
        path: "/dashboard",
        icon: LayoutDashboard,
        allowedRoles: ALL_ROLES,
      },
      {
        name: "Stockout Intelligence",
        path: "/stockouts",
        icon: AlertTriangle,
        allowedRoles: CLINICAL_SUPPLY_ROLES,
      },
      {
        name: "Expiry Management",
        path: "/expiry",
        icon: Clock,
        allowedRoles: CLINICAL_SUPPLY_ROLES,
      },
      {
        name: "Demand Forecasting",
        path: "/forecasting",
        icon: TrendingUp,
        allowedRoles: ALL_ROLES,
      },
    ],
  },
  {
    label: "Operations",
    items: [
      {
        name: "Redistribution",
        path: "/redistribution",
        icon: Truck,
        allowedRoles: CLINICAL_SUPPLY_ROLES,
      },
      {
        name: "Transfer Approvals",
        path: "/approvals",
        icon: ClipboardCheck,
        allowedRoles: CLINICAL_SUPPLY_ROLES,
        badgeKey: "pendingApprovals",
      },
      {
        name: "Procurement",
        path: "/procurement",
        icon: ShoppingCart,
        allowedRoles: ALL_ROLES,
      },
      {
        name: "Inventory",
        path: "/inventory",
        icon: Package,
        allowedRoles: ALL_ROLES,
      },
    ],
  },
  {
    label: "Tools",
    items: [
      {
        name: "AI Assistant",
        path: "/chatbot",
        icon: MessageSquare,
        allowedRoles: ALL_ROLES,
      },
      {
        name: "Notifications",
        path: "/notifications",
        icon: Bell,
        allowedRoles: ALL_ROLES,
        badgeKey: "unreadNotifications",
      },
    ],
  },
];

export default function Sidebar({
  collapsed,
  onToggleCollapse,
  mobileOpen,
  onCloseMobile,
  badgeCounts = {},
}) {
  const { user } = useAuth();
  const location = useLocation();

  useEffect(() => {
    onCloseMobile?.();
  }, [location.pathname, onCloseMobile]);

  const renderSidebarContent = (isCollapsed) => (
    <div
      className="flex h-full flex-col transition-colors duration-200"
      style={{
        backgroundColor: "var(--mr-sidebar-bg)",
        color: "var(--mr-sidebar-text)",
      }}
    >
      {/* Brand Header */}
      <div
        className={`flex h-[72px] shrink-0 items-center border-b border-[var(--mr-sidebar-border)] ${
          isCollapsed ? "justify-center px-2" : "justify-between px-4"
        }`}
      >
        <div className="flex min-w-0 items-center gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-[#0f2744] to-blue-600 text-white shadow-sm ring-1 ring-blue-500/25 dark:from-blue-500/25 dark:to-cyan-500/20 dark:text-blue-400 dark:ring-blue-400/35">
            <ShieldCheck size={21} />
          </div>

          {!isCollapsed && (
            <div className="min-w-0">
              <p className="truncate text-[15px] font-bold tracking-tight text-slate-900 dark:text-white">
                MediRaksha AI
              </p>
              <p className="truncate text-[10px] font-semibold uppercase tracking-[0.16em] text-blue-600 dark:text-cyan-300/85">
                Supply Intelligence
              </p>
            </div>
          )}
        </div>

        {/* Mobile close button */}
        <button
          type="button"
          onClick={onCloseMobile}
          aria-label="Close navigation menu"
          className="rounded-lg p-1.5 text-slate-500 transition hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-white/10 dark:hover:text-white lg:hidden"
        >
          <X size={18} />
        </button>
      </div>

      {/* Navigation Sections */}
      <nav
        aria-label="Main navigation"
        className="flex-1 space-y-5 overflow-y-auto px-3 py-5"
      >
        {NAV_SECTIONS.map((section) => {
          const visibleItems = section.items.filter((item) =>
            hasRole(user, item.allowedRoles)
          );
          if (visibleItems.length === 0) return null;

          return (
            <div key={section.label}>
              {!isCollapsed ? (
                <p className="mb-2 px-3 text-[10px] font-bold uppercase tracking-[0.18em] text-slate-400 dark:text-slate-400/80">
                  {section.label}
                </p>
              ) : (
                <div className="mx-auto mb-2 h-px w-6 bg-slate-200 dark:bg-white/10" />
              )}

              <div className="space-y-1">
                {visibleItems.map((item) => {
                  const Icon = item.icon;
                  const count = item.badgeKey
                    ? Number(badgeCounts[item.badgeKey] || 0)
                    : 0;

                  return (
                    <NavLink
                      key={item.path}
                      to={item.path}
                      title={isCollapsed ? item.name : undefined}
                      className={({ isActive }) =>
                        `group relative flex items-center rounded-xl text-[13px] font-medium transition-all duration-150 ${
                          isCollapsed
                            ? "justify-center px-2 py-2.5"
                            : "justify-between px-3 py-2.5"
                        } ${
                          isActive
                            ? "bg-blue-600 text-white shadow-sm shadow-blue-600/20 dark:bg-blue-600 dark:shadow-blue-950/50"
                            : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-white/[0.06] dark:hover:text-white"
                        }`
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <div
                            className={`flex min-w-0 items-center ${
                              isCollapsed ? "justify-center" : "gap-3"
                            }`}
                          >
                            <Icon
                              size={18}
                              strokeWidth={isActive ? 2.25 : 1.85}
                              className={
                                isActive
                                  ? "shrink-0 text-white"
                                  : "shrink-0 text-slate-400 transition-colors group-hover:text-blue-600 dark:text-slate-400 dark:group-hover:text-cyan-300"
                              }
                            />
                            {!isCollapsed && (
                              <span className="truncate">{item.name}</span>
                            )}
                          </div>

                          {!isCollapsed && count > 0 && (
                            <span
                              className={`num-tabular ml-2 rounded-full px-2 py-0.5 text-[10px] font-bold ${
                                isActive
                                  ? "bg-white/20 text-white"
                                  : "bg-blue-50 text-blue-700 ring-1 ring-blue-200 dark:bg-blue-500/20 dark:text-cyan-200 dark:ring-blue-400/30"
                              }`}
                            >
                              {count > 99 ? "99+" : count}
                            </span>
                          )}

                          {isCollapsed && count > 0 && (
                            <span className="absolute right-2 top-2 h-2 w-2 rounded-full bg-blue-600 ring-2 ring-white dark:bg-cyan-400 dark:ring-[#08162b]" />
                          )}
                        </>
                      )}
                    </NavLink>
                  );
                })}
              </div>
            </div>
          );
        })}
      </nav>

      {/* Footer / Collapse Control */}
      <div className="shrink-0 border-t border-[var(--mr-sidebar-border)] p-3">
        {!isCollapsed && (
          <div
            className="mb-3 rounded-xl border border-[var(--mr-border)] p-3"
            style={{ backgroundColor: "var(--mr-sidebar-card-bg)" }}
          >
            <div className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-emerald-50 text-emerald-600 ring-1 ring-emerald-200/70 dark:bg-emerald-500/15 dark:text-emerald-400 dark:ring-emerald-400/25">
                <Activity size={15} />
              </div>
              <div className="min-w-0">
                <p className="truncate text-xs font-semibold text-slate-900 dark:text-white">
                  PostgreSQL Live Sync
                </p>
                <p className="truncate text-[10px] font-medium text-emerald-600 dark:text-emerald-400">
                  System Operational
                </p>
              </div>
            </div>

            <div className="mt-2.5 flex items-center gap-2 border-t border-[var(--mr-border)] pt-2.5 text-[11px] text-slate-600 dark:text-slate-300">
              <MapPin
                size={13}
                className="shrink-0 text-blue-600 dark:text-cyan-400"
              />
              <span className="truncate">
                {user?.facility_id
                  ? `Facility ${user.facility_id}`
                  : "Vijayawada / NTR District"}
              </span>
            </div>
          </div>
        )}

        <button
          type="button"
          onClick={onToggleCollapse}
          className="hidden w-full items-center justify-center gap-2 rounded-xl border border-[var(--mr-border)] bg-slate-50 px-3 py-2 text-xs font-semibold text-slate-600 transition hover:bg-slate-100 hover:text-slate-900 dark:bg-white/[0.04] dark:text-slate-300 dark:hover:bg-white/[0.1] dark:hover:text-white lg:flex"
          title={isCollapsed ? "Expand sidebar" : "Collapse sidebar"}
        >
          {isCollapsed ? (
            <ChevronsRight size={16} />
          ) : (
            <>
              <ChevronsLeft size={16} />
              <span>Collapse Sidebar</span>
            </>
          )}
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Collapsible Rail */}
      <aside
        className={`hidden shrink-0 border-r border-[var(--mr-sidebar-border)] transition-[width] duration-200 ease-out lg:block ${
          collapsed ? "w-[76px]" : "w-[260px]"
        }`}
      >
        {renderSidebarContent(collapsed)}
      </aside>

      {/* Mobile / Tablet Slide-Over Drawer */}
      {mobileOpen && (
        <div
          className="fixed inset-0 z-50 flex lg:hidden"
          role="dialog"
          aria-modal="true"
          aria-label="Mobile navigation"
        >
          <div
            className="fixed inset-0 bg-slate-950/60 backdrop-blur-[2px]"
            onClick={onCloseMobile}
          />
          <aside className="relative z-10 h-full w-[270px] max-w-[85vw] border-r border-[var(--mr-sidebar-border)] shadow-2xl">
            {renderSidebarContent(false)}
          </aside>
        </div>
      )}
    </>
  );
}
