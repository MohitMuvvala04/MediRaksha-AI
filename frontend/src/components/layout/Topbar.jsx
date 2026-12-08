import {
  Bell,
  LogOut,
  MapPin,
  Menu,
  Building2,
  PanelLeft,
  Sun,
  Moon,
} from "lucide-react";
import { useAuth } from "../../context/AuthContext";
import { useTheme } from "../../hooks/useTheme";
import { useLocation, useNavigate } from "react-router-dom";
import { ROUTE_META, isDemoUser } from "../../utils/roles";
import { formatRoleLabel } from "../../utils/formatters";

function getInitials(name) {
  if (!name) return "U";
  const parts = String(name).trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export default function Topbar({
  onOpenMobile,
  onToggleCollapse,
  badgeCounts = {},
}) {
  const { user, logout } = useAuth();
  const { isDark, toggleTheme } = useTheme();
  const navigate = useNavigate();
  const location = useLocation();

  const meta = ROUTE_META[location.pathname] || {
    title: "Healthcare Intelligence",
    subtitle: "Vijayawada / NTR District",
    section: "Workspace",
  };

  const unreadCount = Number(badgeCounts.unreadNotifications || 0);

  const handleLogout = () => {
    logout();
    navigate("/login");
  };

  return (
    <header className="mr-glass sticky top-0 z-30 flex h-[72px] shrink-0 items-center justify-between gap-4 border-b px-4 shadow-2xs transition-colors duration-200 sm:px-6 lg:px-8">
      {/* Left: Mobile trigger + Collapse trigger + Dynamic Route Title */}
      <div className="flex min-w-0 items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobile}
          aria-label="Open navigation menu"
          className="mr-btn-secondary flex h-10 w-10 shrink-0 items-center justify-center rounded-xl lg:hidden"
        >
          <Menu size={19} />
        </button>

        <button
          type="button"
          onClick={onToggleCollapse}
          aria-label="Toggle sidebar"
          title="Toggle sidebar"
          className="mr-btn-secondary hidden h-9 w-9 shrink-0 items-center justify-center rounded-xl lg:flex"
        >
          <PanelLeft size={17} />
        </button>

        <div className="min-w-0">
          <div className="flex items-center gap-2">
            <span className="hidden text-[11px] font-semibold uppercase tracking-wider text-blue-600 dark:text-cyan-400 sm:inline">
              {meta.section}
            </span>
            <span className="hidden text-slate-300 dark:text-slate-600 sm:inline">
              /
            </span>
            <h2 className="truncate text-base font-bold tracking-tight text-slate-900 dark:text-white sm:text-lg">
              {meta.title}
            </h2>
          </div>

          <p className="hidden truncate text-xs text-slate-500 dark:text-slate-400 md:block">
            {meta.subtitle}
          </p>
        </div>
      </div>

      {/* Right: Demo Badge, Scope Pill, Theme Toggle, Notifications, User Profile, Sign Out */}
      <div className="flex shrink-0 items-center gap-2 sm:gap-3">
        {isDemoUser(user) && (
          <span
            data-testid="demo-mode-badge"
            className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-1 text-[11px] font-bold uppercase tracking-wider text-amber-800 dark:border-amber-400/40 dark:bg-amber-500/15 dark:text-amber-200"
          >
            <span className="h-1.5 w-1.5 rounded-full bg-amber-500 dark:bg-amber-300" />
            <span>DEMO MODE</span>
          </span>
        )}

        {/* Region / Facility Scope Pill */}
        <div className="hidden items-center gap-1.5 rounded-full border border-[var(--mr-border)] bg-slate-50 px-3 py-1.5 text-xs font-medium text-slate-600 dark:bg-[#112748] dark:text-slate-300 xl:flex">
          {user?.facility_id ? (
            <>
              <Building2
                size={13}
                className="text-blue-600 dark:text-cyan-400"
              />
              <span>Facility: {user.facility_id}</span>
            </>
          ) : (
            <>
              <MapPin
                size={13}
                className="text-blue-600 dark:text-cyan-400"
              />
              <span>Vijayawada / NTR District</span>
            </>
          )}
        </div>

        {/* Light / Dark Theme Toggle */}
        <button
          type="button"
          onClick={toggleTheme}
          aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
          title={isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
          className="mr-btn-secondary flex h-10 w-10 items-center justify-center rounded-xl transition-transform active:scale-95"
        >
          {isDark ? (
            <Sun size={18} className="text-amber-300 transition-transform duration-200" />
          ) : (
            <Moon size={18} className="text-slate-700 transition-transform duration-200" />
          )}
        </button>

        {/* Notifications Button with Unread Counter */}
        <button
          type="button"
          onClick={() => navigate("/notifications")}
          aria-label="Open notifications"
          title="Notifications"
          className="mr-btn-secondary relative flex h-10 w-10 items-center justify-center rounded-xl"
        >
          <Bell size={18} />
          {unreadCount > 0 && (
            <span className="num-tabular absolute -right-1 -top-1 flex h-5 min-w-[20px] items-center justify-center rounded-full bg-red-600 px-1 text-[10px] font-bold text-white ring-2 ring-white dark:ring-[#0a192f]">
              {unreadCount > 99 ? "99+" : unreadCount}
            </span>
          )}
        </button>

        {/* User Profile */}
        <div className="flex items-center gap-2.5 border-l border-[var(--mr-border)] pl-2.5 sm:pl-3.5">
          <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-[#0f2744] to-blue-600 text-xs font-bold text-white shadow-xs ring-1 ring-blue-500/20 dark:from-blue-600 dark:to-cyan-500">
            {getInitials(user?.full_name)}
          </div>

          <div className="hidden min-w-0 sm:block">
            <p className="max-w-[160px] truncate text-sm font-semibold text-slate-900 dark:text-white">
              {user?.full_name || "User"}
            </p>
            <p className="max-w-[160px] truncate text-[11px] font-medium text-blue-700 dark:text-cyan-300">
              {formatRoleLabel(user?.role)}
            </p>
          </div>
        </div>

        {/* Logout */}
        <button
          type="button"
          onClick={handleLogout}
          className="flex h-10 items-center gap-2 rounded-xl border border-[var(--mr-border)] bg-[var(--mr-surface)] px-3 text-xs font-semibold text-slate-700 shadow-2xs transition hover:border-red-300 hover:bg-red-50 hover:text-red-600 dark:text-slate-200 dark:hover:border-red-500/40 dark:hover:bg-red-500/15 dark:hover:text-red-300"
          title="Sign out"
        >
          <LogOut size={16} />
          <span className="hidden md:inline">Sign Out</span>
        </button>
      </div>
    </header>
  );
}
