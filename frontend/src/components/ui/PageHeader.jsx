import { MapPin } from "lucide-react";

/**
 * Standardized enterprise page header supporting Light and Dark themes.
 */
export default function PageHeader({
  title,
  subtitle,
  badge,
  meta,
  actions,
  variant = "light",
}) {
  if (variant === "hero") {
    return (
      <section className="relative overflow-hidden rounded-2xl border border-[#1e3a5f] bg-gradient-to-br from-[#0a192f] via-[#0f2744] to-[#17365d] p-6 text-white shadow-md dark:border-blue-400/20 dark:from-[#08172d] dark:via-[#0d2240] dark:to-[#132f57] sm:p-7">
        <div className="pointer-events-none absolute -right-16 -top-16 h-56 w-56 rounded-full bg-blue-500/15 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-24 right-1/3 h-48 w-48 rounded-full bg-cyan-400/10 blur-3xl" />

        <div className="relative flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="min-w-0">
            {badge && (
              <div className="mb-3 inline-flex items-center gap-2 rounded-full border border-blue-400/25 bg-blue-500/15 px-3 py-1 text-xs font-medium text-blue-100">
                {badge}
              </div>
            )}

            <h1 className="text-2xl font-bold tracking-tight text-white sm:text-3xl">
              {title}
            </h1>

            {subtitle && (
              <p className="mt-1.5 max-w-2xl text-sm text-slate-300">
                {subtitle}
              </p>
            )}
          </div>

          {actions && (
            <div className="flex flex-wrap items-center gap-2.5">
              {actions}
            </div>
          )}
        </div>

        {meta && (
          <div className="relative mt-5 flex flex-wrap items-center gap-3 border-t border-white/10 pt-4 text-xs text-slate-300">
            {meta}
          </div>
        )}
      </section>
    );
  }

  return (
    <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
      <div className="min-w-0">
        {badge && (
          <div className="mb-1.5 inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700 dark:border-blue-400/30 dark:bg-blue-500/15 dark:text-cyan-300">
            <MapPin size={12} />
            {badge}
          </div>
        )}
        <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-2xl">
          {title}
        </h1>
        {subtitle && (
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            {subtitle}
          </p>
        )}
      </div>

      {actions && (
        <div className="flex flex-wrap items-center gap-2.5">{actions}</div>
      )}
    </div>
  );
}
