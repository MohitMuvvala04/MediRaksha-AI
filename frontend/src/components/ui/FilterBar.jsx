import { Search, Download, X } from "lucide-react";

/**
 * Theme-aware toolbar for search, segmented filter pills, dropdown selects, and CSV export.
 */
export default function FilterBar({
  search,
  onSearchChange,
  searchPlaceholder = "Search...",
  pills,
  activePill,
  onPillChange,
  selects = [],
  onExport,
  exportLabel = "Export CSV",
  exportDisabled = false,
  extra,
}) {
  return (
    <div className="mr-card flex flex-col gap-3 rounded-2xl p-4">
      <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
        {/* Search Input */}
        {onSearchChange && (
          <div className="relative w-full lg:max-w-sm">
            <Search
              size={16}
              className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
            />
            <input
              type="text"
              value={search}
              onChange={(e) => onSearchChange(e.target.value)}
              placeholder={searchPlaceholder}
              className="mr-input w-full rounded-xl py-2 pl-10 pr-9 text-sm"
            />
            {search && (
              <button
                type="button"
                onClick={() => onSearchChange("")}
                aria-label="Clear search"
                className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-400 hover:bg-slate-200/60 hover:text-slate-700 dark:hover:bg-white/10 dark:hover:text-white"
              >
                <X size={14} />
              </button>
            )}
          </div>
        )}

        {/* Dropdowns & Actions */}
        <div className="flex flex-wrap items-center gap-2.5">
          {selects.map((sel) => (
            <select
              key={sel.label || sel.value}
              aria-label={sel.label}
              value={sel.value}
              onChange={(e) => sel.onChange(e.target.value)}
              className="mr-input rounded-xl px-3.5 py-2 text-sm font-medium"
            >
              {sel.options.map((opt) => (
                <option
                  key={opt.value}
                  value={opt.value}
                  className="bg-white text-slate-900 dark:bg-[#0d1f3a] dark:text-slate-100"
                >
                  {opt.label}
                </option>
              ))}
            </select>
          ))}

          {extra}

          {onExport && (
            <button
              type="button"
              onClick={onExport}
              disabled={exportDisabled}
              className="mr-btn-secondary inline-flex items-center gap-2 rounded-xl px-3.5 py-2 text-sm font-medium disabled:opacity-50"
            >
              <Download size={15} />
              <span>{exportLabel}</span>
            </button>
          )}
        </div>
      </div>

      {/* Segmented Filter Pills */}
      {Array.isArray(pills) && pills.length > 0 && (
        <div className="flex flex-wrap items-center gap-1.5 border-t border-[var(--mr-border)] pt-3">
          {pills.map((pill) => {
            const isActive = activePill === pill.value;
            return (
              <button
                key={pill.value}
                type="button"
                onClick={() => onPillChange(pill.value)}
                className={`inline-flex items-center gap-1.5 rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                  isActive
                    ? "bg-[#0f2744] text-white shadow-xs dark:bg-blue-600 dark:text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200/80 hover:text-slate-900 dark:bg-[#112748] dark:text-slate-300 dark:hover:bg-blue-500/20 dark:hover:text-white"
                }`}
              >
                <span>{pill.label}</span>
                {pill.count !== undefined && (
                  <span
                    className={`num-tabular rounded-full px-1.5 py-0.5 text-[10px] ${
                      isActive
                        ? "bg-white/20 text-white"
                        : "bg-white text-slate-600 dark:bg-[#08162b] dark:text-slate-300"
                    }`}
                  >
                    {pill.count}
                  </span>
                )}
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
