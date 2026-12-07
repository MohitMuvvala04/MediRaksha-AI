import { formatNumber } from "../../utils/formatters";

const TONE_MAP = {
  blue: {
    bar: "bg-blue-600 dark:bg-blue-500",
    iconBg:
      "bg-blue-50 text-blue-600 ring-1 ring-blue-100 dark:bg-blue-500/15 dark:text-blue-400 dark:ring-blue-400/25",
  },
  navy: {
    bar: "bg-[#0f2744] dark:bg-cyan-400",
    iconBg:
      "bg-slate-100 text-[#0f2744] ring-1 ring-slate-200 dark:bg-cyan-500/15 dark:text-cyan-300 dark:ring-cyan-400/25",
  },
  red: {
    bar: "bg-red-600 dark:bg-red-500",
    iconBg:
      "bg-red-50 text-red-600 ring-1 ring-red-100 dark:bg-red-500/15 dark:text-red-300 dark:ring-red-400/25",
  },
  amber: {
    bar: "bg-amber-500 dark:bg-amber-400",
    iconBg:
      "bg-amber-50 text-amber-600 ring-1 ring-amber-100 dark:bg-amber-500/15 dark:text-amber-300 dark:ring-amber-400/25",
  },
  emerald: {
    bar: "bg-emerald-600 dark:bg-emerald-400",
    iconBg:
      "bg-emerald-50 text-emerald-600 ring-1 ring-emerald-100 dark:bg-emerald-500/15 dark:text-emerald-300 dark:ring-emerald-400/25",
  },
  slate: {
    bar: "bg-slate-400 dark:bg-slate-500",
    iconBg:
      "bg-slate-100 text-slate-600 ring-1 ring-slate-200 dark:bg-slate-500/15 dark:text-slate-300 dark:ring-slate-400/25",
  },
};

/**
 * Enterprise KPI metric card supporting Light and Dark themes.
 */
export default function KpiCard({
  title,
  value,
  subtitle,
  icon: Icon,
  tone = "blue",
  format = true,
  suffix = "",
  onClick,
  active = false,
}) {
  const palette = TONE_MAP[tone] || TONE_MAP.blue;
  const displayValue =
    value === "—" || value === null || value === undefined
      ? "—"
      : format && typeof value !== "string"
        ? formatNumber(value)
        : format && !Number.isNaN(Number(value))
          ? formatNumber(value)
          : value;

  const Component = onClick ? "button" : "div";

  return (
    <Component
      type={onClick ? "button" : undefined}
      onClick={onClick}
      className={`mr-card group relative w-full overflow-hidden rounded-2xl p-5 text-left ${
        active
          ? "!border-blue-500 ring-2 ring-blue-500/25 shadow-md dark:!border-blue-400"
          : "hover:border-slate-300 dark:hover:border-blue-400/35"
      } ${onClick ? "cursor-pointer hover:-translate-y-0.5" : ""}`}
    >
      <div className={`absolute inset-x-0 top-0 h-1 ${palette.bar}`} />

      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate text-xs font-semibold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            {title}
          </p>

          <p className="num-tabular mt-2.5 text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-[28px]">
            {displayValue}
            {suffix && displayValue !== "—" ? (
              <span className="ml-1 text-sm font-medium text-slate-500 dark:text-slate-400">
                {suffix}
              </span>
            ) : null}
          </p>

          {subtitle && (
            <p className="mt-1.5 truncate text-xs text-slate-500 dark:text-slate-400">
              {subtitle}
            </p>
          )}
        </div>

        {Icon && (
          <div
            className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-xl transition-transform duration-200 group-hover:scale-105 ${palette.iconBg}`}
          >
            <Icon size={20} strokeWidth={2} />
          </div>
        )}
      </div>
    </Component>
  );
}
