import {
  ShieldCheck,
  Lock,
  Activity,
  MapPin,
  Sun,
  Moon,
} from "lucide-react";
import { useTheme } from "../../hooks/useTheme";
import SupplyChainNetwork from "./SupplyChainNetwork";

const CAPABILITY_PILLS = [
  "Predictive Stockout Detection",
  "Batch Expiry Prevention",
  "Smart Redistribution",
];

/**
 * Shared split-screen authentication shell with animated SupplyChainNetwork hero,
 * dark/light theme switcher, mobile brand strip, and security indicators.
 */
export default function AuthSplitLayout({ children, maxWidthClass = "max-w-md" }) {
  const { isDark, toggleTheme } = useTheme();

  return (
    <div
      className="relative flex min-h-screen flex-col transition-colors duration-200 lg:flex-row"
      style={{ backgroundColor: "var(--mr-bg)" }}
    >
      {/* Left Animated Healthcare Supply-Chain Hero (Desktop / Laptop) */}
      <section
        className={`relative hidden flex-col justify-between overflow-hidden border-r p-10 lg:flex lg:w-[52%] xl:w-[54%] xl:p-14 ${
          isDark
            ? "border-blue-400/15 bg-gradient-to-br from-[#050d1a] via-[#0a192f] to-[#11294d] text-white"
            : "border-blue-100 bg-gradient-to-br from-[#f6f9ff] via-[#eef4ff] to-[#e4efff] text-slate-900"
        }`}
      >
        <div
          className={`pointer-events-none absolute -left-24 -top-24 h-80 w-80 rounded-full blur-3xl ${
            isDark ? "bg-blue-600/20" : "bg-blue-400/20"
          }`}
        />
        <div
          className={`pointer-events-none absolute -bottom-28 right-0 h-80 w-80 rounded-full blur-3xl ${
            isDark ? "bg-cyan-500/15" : "bg-cyan-400/20"
          }`}
        />

        {/* Brand */}
        <div className="relative flex items-center gap-3.5">
          <div
            className={`flex h-11 w-11 items-center justify-center rounded-2xl shadow-sm ring-1 ${
              isDark
                ? "bg-blue-500/20 text-cyan-300 ring-blue-400/35"
                : "bg-gradient-to-br from-[#0f2744] to-blue-600 text-white ring-blue-500/20"
            }`}
          >
            <ShieldCheck size={24} />
          </div>
          <div>
            <p
              className={`text-lg font-bold tracking-tight ${
                isDark ? "text-white" : "text-slate-900"
              }`}
            >
              MediRaksha AI
            </p>
            <p
              className={`text-[11px] font-semibold uppercase tracking-[0.18em] ${
                isDark ? "text-cyan-300" : "text-blue-700"
              }`}
            >
              Healthcare Supply Intelligence
            </p>
          </div>
        </div>

        {/* Center Network Showcase */}
        <div className="relative my-auto space-y-6 py-6">
          <div className="max-w-xl">
            <div
              className={`mb-3 inline-flex items-center gap-2 rounded-full border px-3 py-1 text-xs font-semibold ${
                isDark
                  ? "border-blue-400/30 bg-blue-500/15 text-cyan-200"
                  : "border-blue-200 bg-white/80 text-blue-700 shadow-2xs"
              }`}
            >
              <Activity size={13} />
              <span>AI-Powered Healthcare Distribution Network</span>
            </div>

            <h1
              className={`text-3xl font-bold leading-tight tracking-tight xl:text-[38px] ${
                isDark ? "text-white" : "text-slate-900"
              }`}
            >
              Intelligent medicine visibility across every facility.
            </h1>

            <p
              className={`mt-3 text-sm leading-relaxed ${
                isDark ? "text-slate-300" : "text-slate-600"
              }`}
            >
              Real-time stockout forecasting, near-expiry waste prevention, and
              automated redistribution routing connecting district warehouses to
              point-of-care pharmacies.
            </p>
          </div>

          <SupplyChainNetwork />

          <div className="flex flex-wrap gap-2">
            {CAPABILITY_PILLS.map((label) => (
              <span
                key={label}
                className={`rounded-full border px-3 py-1 text-xs font-medium ${
                  isDark
                    ? "border-white/10 bg-white/[0.05] text-slate-200"
                    : "border-blue-200/80 bg-white/85 text-slate-700 shadow-2xs"
                }`}
              >
                {label}
              </span>
            ))}
          </div>
        </div>

        {/* Region Footer */}
        <div
          className={`relative flex items-center justify-between border-t pt-4 text-xs ${
            isDark
              ? "border-white/10 text-slate-400"
              : "border-blue-200/70 text-slate-500"
          }`}
        >
          <span className="flex items-center gap-1.5 font-medium">
            <MapPin
              size={14}
              className={isDark ? "text-cyan-400" : "text-blue-600"}
            />
            Vijayawada / NTR District
          </span>
          <span>Enterprise Supply-Chain Platform</span>
        </div>
      </section>

      {/* Right Authentication Column */}
      <main className="relative flex flex-1 flex-col justify-between px-4 py-6 sm:px-8 lg:py-10">
        {/* Top Utility Bar (Mobile Brand + Theme Toggle) */}
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 lg:invisible">
            <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#0f2744] to-blue-600 text-white shadow-sm">
              <ShieldCheck size={21} />
            </div>
            <div>
              <p className="text-base font-bold tracking-tight text-slate-900 dark:text-white">
                MediRaksha AI
              </p>
              <p className="text-[11px] font-medium text-blue-600 dark:text-cyan-300">
                Supply Intelligence
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={toggleTheme}
            aria-label={isDark ? "Switch to light theme" : "Switch to dark theme"}
            title={isDark ? "Switch to Light Mode" : "Switch to Dark Mode"}
            className="mr-btn-secondary inline-flex h-10 items-center gap-2 rounded-xl px-3 text-xs font-semibold"
          >
            {isDark ? (
              <>
                <Sun size={16} className="text-amber-300" />
                <span className="hidden sm:inline">Light</span>
              </>
            ) : (
              <>
                <Moon size={16} className="text-slate-700" />
                <span className="hidden sm:inline">Dark</span>
              </>
            )}
          </button>
        </div>

        {/* Center Card Content */}
        <div className={`mx-auto my-auto w-full ${maxWidthClass} py-6`}>
          <div className="mb-5 lg:hidden">
            <SupplyChainNetwork compact />
          </div>

          {children}
        </div>

        {/* Bottom Security Indicators */}
        <footer className={`mx-auto flex w-full ${maxWidthClass} flex-wrap items-center justify-center gap-x-4 gap-y-2 border-t border-[var(--mr-border)] pt-4 text-xs text-slate-500 dark:text-slate-400`}>
          <span className="inline-flex items-center gap-1.5 font-medium">
            <Lock size={13} className="text-blue-600 dark:text-cyan-400" />
            Secure JWT Authentication
          </span>

          <span
            aria-hidden="true"
            className="hidden h-3.5 w-px bg-[var(--mr-border-strong)] sm:inline-block"
          />

          <span className="inline-flex items-center gap-1.5 font-medium">
            <ShieldCheck size={14} className="text-blue-600 dark:text-cyan-400" />
            Role-Based Access Control
          </span>
        </footer>
      </main>
    </div>
  );
}
