import { useEffect } from "react";
import { X } from "lucide-react";

/**
 * Accessible theme-aware slide-over drawer.
 */
export default function SlideOverDrawer({
  open,
  onClose,
  title,
  subtitle,
  badge,
  children,
  footer,
}) {
  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e) => {
      if (e.key === "Escape") onClose?.();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end"
      role="dialog"
      aria-modal="true"
      aria-label={title || "Details"}
    >
      <div
        className="fixed inset-0 bg-slate-950/55 backdrop-blur-[2px] transition-opacity"
        onClick={onClose}
      />

      <div
        className="animate-mr-slide-right relative z-10 flex h-full w-full max-w-lg flex-col border-l border-[var(--mr-border)] shadow-2xl"
        style={{ backgroundColor: "var(--mr-surface)" }}
      >
        <div className="flex items-start justify-between gap-4 border-b border-[var(--mr-border)] bg-[#0a192f] px-6 py-5 text-white">
          <div className="min-w-0">
            {badge && <div className="mb-2">{badge}</div>}
            <h2 className="truncate text-lg font-bold text-white">{title}</h2>
            {subtitle && (
              <p className="mt-1 text-xs text-slate-300">{subtitle}</p>
            )}
          </div>

          <button
            type="button"
            onClick={onClose}
            aria-label="Close drawer"
            className="rounded-lg p-1.5 text-slate-300 transition hover:bg-white/10 hover:text-white"
          >
            <X size={18} />
          </button>
        </div>

        <div className="min-h-0 flex-1 overflow-y-auto p-6">{children}</div>

        {footer && (
          <div className="border-t border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] px-6 py-4">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
}
