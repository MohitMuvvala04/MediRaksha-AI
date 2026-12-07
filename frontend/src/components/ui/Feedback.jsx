import { AlertTriangle, RefreshCw } from "lucide-react";

/**
 * Theme-aware skeleton placeholders and error feedback blocks.
 */
export function PageSkeleton({ cards = 4, rows = 6 }) {
  return (
    <div className="animate-pulse space-y-6">
      <div className="flex items-center justify-between">
        <div className="space-y-2">
          <div className="h-7 w-56 max-w-full rounded-lg bg-slate-200 dark:bg-slate-700/60" />
          <div className="h-4 w-80 max-w-full rounded-lg bg-slate-200/70 dark:bg-slate-800" />
        </div>
        <div className="h-10 w-28 rounded-xl bg-slate-200 dark:bg-slate-700/60" />
      </div>

      <div
        className={`grid grid-cols-1 gap-4 sm:grid-cols-2 ${
          cards === 3 ? "xl:grid-cols-3" : "xl:grid-cols-4"
        }`}
      >
        {Array.from({ length: cards }).map((_, i) => (
          <div key={i} className="mr-card h-28 rounded-2xl p-5">
            <div className="h-3 w-24 rounded bg-slate-200 dark:bg-slate-700/60" />
            <div className="mt-4 h-7 w-16 rounded bg-slate-200 dark:bg-slate-700/60" />
            <div className="mt-2 h-3 w-32 rounded bg-slate-100 dark:bg-slate-800" />
          </div>
        ))}
      </div>

      <div className="mr-card rounded-2xl p-5">
        <div className="mb-4 h-10 w-full rounded-xl bg-slate-100 dark:bg-slate-800/80" />
        <div className="space-y-3">
          {Array.from({ length: rows }).map((_, i) => (
            <div
              key={i}
              className="h-11 w-full rounded-lg bg-slate-100/80 dark:bg-slate-800/60"
            />
          ))}
        </div>
      </div>
    </div>
  );
}

export function ErrorBanner({ title = "Unable to load data", message, onRetry }) {
  return (
    <div
      role="alert"
      className="rounded-2xl border border-red-200 bg-red-50/90 p-6 shadow-xs dark:border-red-500/30 dark:bg-red-500/10"
    >
      <div className="flex items-start gap-3">
        <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-red-100 text-red-600 dark:bg-red-500/20 dark:text-red-300">
          <AlertTriangle size={20} />
        </div>
        <div className="min-w-0 flex-1">
          <h3 className="text-sm font-bold text-red-900 dark:text-red-200">
            {title}
          </h3>
          <p className="mt-1 text-sm text-red-700 dark:text-red-300">
            {message}
          </p>
          {onRetry && (
            <button
              type="button"
              onClick={onRetry}
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-red-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-red-700"
            >
              <RefreshCw size={14} />
              Retry Request
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
