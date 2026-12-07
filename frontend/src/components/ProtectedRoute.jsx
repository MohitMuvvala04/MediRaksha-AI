import { Navigate, Link } from "react-router-dom";
import { ShieldAlert, ShieldCheck, ArrowLeft } from "lucide-react";
import { useAuth } from "../context/AuthContext";
import { hasRole } from "../utils/roles";
import { formatRoleLabel } from "../utils/formatters";

export default function ProtectedRoute({ children, allowedRoles }) {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <div
        className="flex min-h-screen flex-col items-center justify-center px-4 transition-colors"
        style={{ backgroundColor: "var(--mr-bg)", color: "var(--mr-text)" }}
      >
        <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-blue-600/10 ring-1 ring-blue-500/30 dark:bg-blue-500/15">
          <ShieldCheck
            size={28}
            className="animate-pulse text-blue-600 dark:text-blue-400"
          />
        </div>
        <p className="mt-4 text-sm font-semibold tracking-wide text-slate-900 dark:text-white">
          MediRaksha AI
        </p>
        <p className="mt-1 text-xs text-slate-500 dark:text-slate-400">
          Verifying your authenticated session...
        </p>
      </div>
    );
  }

  if (!user) {
    return <Navigate to="/login" replace />;
  }

  if (allowedRoles && !hasRole(user, allowedRoles)) {
    return (
      <div className="flex min-h-[65vh] items-center justify-center p-4">
        <div className="mr-card w-full max-w-md rounded-2xl p-8 text-center">
          <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-amber-50 text-amber-600 ring-1 ring-amber-200 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/30">
            <ShieldAlert size={24} />
          </div>
          <h2 className="mt-4 text-lg font-bold text-slate-900 dark:text-white">
            Role Access Restricted
          </h2>
          <p className="mt-2 text-sm text-slate-500 dark:text-slate-400">
            Your signed-in role (
            <span className="font-semibold text-slate-700 dark:text-slate-200">
              {formatRoleLabel(user.role)}
            </span>
            ) does not have permission to view this module.
          </p>
          <Link
            to="/dashboard"
            className="mt-6 inline-flex items-center gap-2 rounded-xl bg-blue-600 px-4 py-2.5 text-sm font-semibold text-white transition hover:bg-blue-700"
          >
            <ArrowLeft size={16} />
            Back to Dashboard
          </Link>
        </div>
      </div>
    );
  }

  return children;
}
