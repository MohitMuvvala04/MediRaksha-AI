import { useMemo } from "react";
import { useTheme } from "../../hooks/useTheme";

export const SEVERITY_PALETTE = {
  red: {
    solid: "#ef4444",
    light: "#f87171",
    dark: "#b91c1c",
  },
  amber: {
    solid: "#f59e0b",
    light: "#fbbf24",
    dark: "#d97706",
  },
  orange: {
    solid: "#f97316",
    light: "#fb923c",
    dark: "#c2410c",
  },
  emerald: {
    solid: "#10b981",
    light: "#34d399",
    dark: "#047857",
  },
  blue: {
    solid: "#3b82f6",
    light: "#60a5fa",
    dark: "#1d4ed8",
  },
  cyan: {
    solid: "#06b6d4",
    light: "#22d3ee",
    dark: "#0e7490",
  },
  navy: {
    solid: "#1e3a8a",
    light: "#3b82f6",
    dark: "#0f2744",
  },
  slate: {
    solid: "#94a3b8",
    light: "#cbd5e1",
    dark: "#64748b",
  },
};

export function useChartTheme() {
  const { isDark } = useTheme();

  const reducedMotion = useMemo(() => {
    if (typeof window === "undefined" || !window.matchMedia) return false;
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  }, []);

  return useMemo(
    () => ({
      isDark,
      reducedMotion,
      animDuration: reducedMotion ? 0 : 520,
      gridColor: isDark ? "rgba(148, 163, 184, 0.14)" : "#e2e8f0",
      tickColor: isDark ? "#94a3b8" : "#64748b",
      strongTickColor: isDark ? "#cbd5e1" : "#334155",
      cursorFill: isDark ? "rgba(59, 130, 246, 0.10)" : "#f1f5f9",
      sliceStroke: isDark ? "#0d1f3a" : "#ffffff",
      ringBevel: isDark
        ? "rgba(148, 163, 184, 0.14)"
        : "rgba(15, 23, 42, 0.06)",
    }),
    [isDark, reducedMotion]
  );
}

export function resolveToneKey(color) {
  const c = String(color || "").toLowerCase();
  if (c.includes("dc2626") || c.includes("ef4444") || c.includes("b91c1c"))
    return "red";
  if (c.includes("f97316")) return "orange";
  if (c.includes("f59e0b") || c.includes("d97706")) return "amber";
  if (c.includes("10b981") || c.includes("22c55e") || c.includes("059669"))
    return "emerald";
  if (c.includes("06b6d4") || c.includes("22d3ee") || c.includes("0284c7"))
    return "cyan";
  if (c.includes("0f2744") || c.includes("1e3a8a")) return "navy";
  if (c.includes("94a3b8") || c.includes("64748b")) return "slate";
  return "blue";
}
