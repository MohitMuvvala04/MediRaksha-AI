import { useEffect, useId, useState } from "react";
import {
  Building2,
  Hospital,
  Pill,
  ShieldPlus,
  Stethoscope,
  Warehouse,
} from "lucide-react";
import { useTheme } from "../../hooks/useTheme";

const NETWORK_ROUTES = [
  {
    id: "r-warehouse",
    path: "M 110 88 Q 185 110 240 165",
    duration: "3.4s",
    delay: "0s",
    color: "primary",
  },
  {
    id: "r-hospital",
    path: "M 240 165 Q 305 112 374 88",
    duration: "3.1s",
    delay: "0.4s",
    color: "cyan",
  },
  {
    id: "r-clinic",
    path: "M 240 165 Q 322 155 394 176",
    duration: "2.9s",
    delay: "1.1s",
    color: "primary",
  },
  {
    id: "r-pharmacy",
    path: "M 240 165 Q 304 226 368 258",
    duration: "3.6s",
    delay: "0.7s",
    color: "cyan",
  },
  {
    id: "r-phc",
    path: "M 240 165 Q 178 228 112 256",
    duration: "3.3s",
    delay: "1.5s",
    color: "primary",
  },
  {
    id: "r-depot",
    path: "M 240 165 Q 158 162 84 178",
    duration: "3.2s",
    delay: "0.9s",
    color: "cyan",
  },
  // Secondary inter-facility balancing path
  {
    id: "r-peer-1",
    path: "M 110 88 Q 240 52 374 88",
    duration: "4.6s",
    delay: "0.2s",
    color: "cyan",
    secondary: true,
  },
  {
    id: "r-peer-2",
    path: "M 112 256 Q 240 290 368 258",
    duration: "4.8s",
    delay: "1.2s",
    color: "primary",
    secondary: true,
  },
];

const FACILITY_NODES = [
  {
    id: "warehouse",
    label: "District Warehouse",
    xPct: 22.9,
    yPct: 26.6,
    icon: Warehouse,
  },
  {
    id: "hospital",
    label: "General Hospital",
    xPct: 77.9,
    yPct: 26.6,
    icon: Hospital,
  },
  {
    id: "clinic",
    label: "Community Clinic",
    xPct: 82.1,
    yPct: 53.3,
    icon: Stethoscope,
  },
  {
    id: "pharmacy",
    label: "Retail & PHC Pharmacy",
    xPct: 76.7,
    yPct: 78.2,
    icon: Pill,
  },
  {
    id: "phc",
    label: "Health Center",
    xPct: 23.3,
    yPct: 77.6,
    icon: Building2,
  },
  {
    id: "depot",
    label: "Regional Hub",
    xPct: 17.5,
    yPct: 53.9,
    icon: ShieldPlus,
  },
];

function usePrefersReducedMotion() {
  const [reduced, setReduced] = useState(() => {
    if (typeof window === "undefined" || !window.matchMedia) return false;
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  });

  useEffect(() => {
    if (!window.matchMedia) return undefined;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = (e) => setReduced(e.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  return reduced;
}

/**
 * Animated SVG + HTML overlay illustrating MediRaksha AI's district medicine supply-chain network.
 */
export default function SupplyChainNetwork({ compact = false }) {
  const { isDark } = useTheme();
  const reducedMotion = usePrefersReducedMotion();
  const uid = useId().replace(/:/g, "");

  const primaryStroke = isDark ? "#3b82f6" : "#2563eb";
  const cyanStroke = isDark ? "#22d3ee" : "#0284c7";
  const baseLineStroke = isDark
    ? "rgba(148, 163, 184, 0.22)"
    : "rgba(37, 99, 235, 0.18)";
  const ringStroke = isDark
    ? "rgba(59, 130, 246, 0.16)"
    : "rgba(37, 99, 235, 0.12)";

  if (compact) {
    return (
      <div
        aria-hidden="true"
        className={`relative overflow-hidden rounded-2xl border p-4 ${
          isDark
            ? "border-blue-400/20 bg-gradient-to-br from-[#071529] via-[#0b1f3b] to-[#112c52]"
            : "border-blue-200/80 bg-gradient-to-br from-[#f4f8ff] via-[#ebf3ff] to-[#e2eeff]"
        }`}
      >
        <svg
          viewBox="0 0 360 110"
          className="h-24 w-full"
          fill="none"
          xmlns="http://www.w3.org/2000/svg"
        >
          <defs>
            <linearGradient id={`${uid}-c-grad`} x1="0" y1="0" x2="1" y2="0">
              <stop offset="0%" stopColor={primaryStroke} stopOpacity="0.25" />
              <stop offset="50%" stopColor={cyanStroke} stopOpacity="0.8" />
              <stop offset="100%" stopColor={primaryStroke} stopOpacity="0.25" />
            </linearGradient>
          </defs>

          <path
            d="M 38 55 Q 110 20 180 55 T 322 55"
            stroke={baseLineStroke}
            strokeWidth="1.5"
          />
          <path
            d="M 38 55 Q 110 90 180 55 T 322 55"
            stroke={`url(#${uid}-c-grad)`}
            strokeWidth="1.75"
            strokeDasharray="6 6"
            className={reducedMotion ? "" : "animate-mr-flow"}
          />

          {!reducedMotion && (
            <>
              <circle r="3.5" fill={cyanStroke}>
                <animateMotion
                  dur="3.4s"
                  repeatCount="indefinite"
                  path="M 38 55 Q 110 20 180 55 T 322 55"
                />
              </circle>
              <circle r="3.5" fill={primaryStroke}>
                <animateMotion
                  dur="3.8s"
                  begin="1s"
                  repeatCount="indefinite"
                  path="M 322 55 Q 250 90 180 55 T 38 55"
                />
              </circle>
            </>
          )}

          {/* Left Facility, Center Hub, Right Facility */}
          <circle
            cx="38"
            cy="55"
            r="14"
            fill={isDark ? "#0d1f3a" : "#ffffff"}
            stroke={primaryStroke}
            strokeOpacity="0.45"
          />
          <circle
            cx="180"
            cy="55"
            r="22"
            fill={isDark ? "#0f2744" : "#2563eb"}
            stroke={cyanStroke}
            strokeOpacity="0.65"
            strokeWidth="1.5"
          />
          {/* Medical Cross inside Center Hub */}
          <rect x="177" y="45" width="6" height="20" rx="1.5" fill="#ffffff" />
          <rect x="170" y="52" width="20" height="6" rx="1.5" fill="#ffffff" />

          <circle
            cx="322"
            cy="55"
            r="14"
            fill={isDark ? "#0d1f3a" : "#ffffff"}
            stroke={cyanStroke}
            strokeOpacity="0.45"
          />
        </svg>
      </div>
    );
  }

  return (
    <div
      aria-hidden="true"
      className={`pointer-events-none relative mx-auto aspect-[480/330] w-full max-w-[540px] select-none overflow-hidden rounded-3xl border shadow-lg ${
        isDark
          ? "border-blue-400/20 bg-[#07162b]/75 shadow-slate-950/60"
          : "border-blue-200/80 bg-white/75 shadow-blue-900/10"
      } backdrop-blur-sm`}
    >
      {/* Subtle Ambient Radial Glow */}
      <div
        className={`absolute left-1/2 top-1/2 h-52 w-52 -translate-x-1/2 -translate-y-1/2 rounded-full blur-3xl ${
          isDark ? "bg-blue-500/20" : "bg-blue-400/15"
        }`}
      />

      <svg
        viewBox="0 0 480 330"
        className="relative h-full w-full"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
      >
        <defs>
          {/* Subtle Grid Pattern */}
          <pattern
            id={`${uid}-grid`}
            width="24"
            height="24"
            patternUnits="userSpaceOnUse"
          >
            <path
              d="M 24 0 L 0 0 0 24"
              fill="none"
              stroke={
                isDark
                  ? "rgba(148, 163, 184, 0.06)"
                  : "rgba(37, 99, 235, 0.05)"
              }
              strokeWidth="1"
            />
          </pattern>

          <radialGradient id={`${uid}-hub-glow`} cx="50%" cy="50%" r="50%">
            <stop
              offset="0%"
              stopColor={isDark ? "#22d3ee" : "#3b82f6"}
              stopOpacity="0.32"
            />
            <stop
              offset="100%"
              stopColor={isDark ? "#3b82f6" : "#2563eb"}
              stopOpacity="0"
            />
          </radialGradient>

          <filter id={`${uid}-particle-glow`} x="-60%" y="-60%" width="220%" height="220%">
            <feGaussianBlur stdDeviation="2.2" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* Background Grid */}
        <rect width="480" height="330" fill={`url(#${uid}-grid)`} />

        {/* Concentric Distribution Rings */}
        <circle
          cx="240"
          cy="165"
          r="74"
          stroke={ringStroke}
          strokeWidth="1"
          strokeDasharray="4 4"
        />
        <circle
          cx="240"
          cy="165"
          r="134"
          stroke={ringStroke}
          strokeWidth="1"
        />

        {/* Hub Glow Halo */}
        <circle
          cx="240"
          cy="165"
          r="64"
          fill={`url(#${uid}-hub-glow)`}
          className={reducedMotion ? "" : "animate-mr-hub-pulse"}
        />

        {/* Network Connection Lines & Flowing Medicine Particles */}
        {NETWORK_ROUTES.map((route) => {
          const activeColor =
            route.color === "cyan" ? cyanStroke : primaryStroke;

          return (
            <g key={route.id}>
              {/* Static Track */}
              <path
                d={route.path}
                stroke={baseLineStroke}
                strokeWidth={route.secondary ? 1.15 : 1.75}
              />

              {/* Animated Dashed Flow */}
              <path
                d={route.path}
                stroke={activeColor}
                strokeOpacity={route.secondary ? 0.35 : 0.65}
                strokeWidth={route.secondary ? 1.2 : 1.75}
                strokeDasharray="6 10"
                className={reducedMotion ? "" : "animate-mr-flow"}
              />

              {/* Flowing Medicine Packet Particle */}
              {!reducedMotion && (
                <circle
                  r={route.secondary ? 2.6 : 3.4}
                  fill={activeColor}
                  filter={`url(#${uid}-particle-glow)`}
                >
                  <animateMotion
                    dur={route.duration}
                    begin={route.delay}
                    repeatCount="indefinite"
                    path={route.path}
                  />
                </circle>
              )}
            </g>
          );
        })}

        {/* Central Healthcare Distribution Hub */}
        <g>
          <circle
            cx="240"
            cy="165"
            r="34"
            fill={isDark ? "#0d2240" : "#ffffff"}
            stroke={isDark ? "#3b82f6" : "#2563eb"}
            strokeWidth="2"
          />
          <circle
            cx="240"
            cy="165"
            r="26"
            fill="none"
            stroke={cyanStroke}
            strokeOpacity="0.45"
            strokeWidth="1"
          />
          {/* Medical Cross Emblem */}
          <rect
            x="236"
            y="151"
            width="8"
            height="28"
            rx="2"
            fill={isDark ? "#3b82f6" : "#2563eb"}
          />
          <rect
            x="226"
            y="161"
            width="28"
            height="8"
            rx="2"
            fill={isDark ? "#22d3ee" : "#0284c7"}
          />
        </g>
      </svg>

      {/* Center Hub Caption */}
      <div
        className="pointer-events-none absolute left-1/2 top-[62%] -translate-x-1/2 whitespace-nowrap rounded-full px-2.5 py-0.5 text-[10px] font-bold tracking-wide shadow-xs"
        style={{
          backgroundColor: isDark ? "rgba(10, 25, 47, 0.9)" : "rgba(255, 255, 255, 0.95)",
          color: isDark ? "#e2e8f0" : "#0f172a",
          border: `1px solid ${isDark ? "rgba(59, 130, 246, 0.35)" : "rgba(37, 99, 235, 0.25)"}`,
        }}
      >
        Central Hub
      </div>

      {/* Connected Facility Nodes */}
      {FACILITY_NODES.map((node) => {
        const Icon = node.icon;
        return (
          <div
            key={node.id}
            style={{ left: `${node.xPct}%`, top: `${node.yPct}%` }}
            className="absolute -translate-x-1/2 -translate-y-1/2"
          >
            <div className="flex flex-col items-center">
              <div
                className={`relative flex h-10 w-10 items-center justify-center rounded-xl border shadow-sm ${
                  isDark
                    ? "border-blue-400/35 bg-[#0d2240]/95 text-cyan-300 shadow-slate-950/60"
                    : "border-blue-200 bg-white text-blue-600 shadow-blue-900/10"
                }`}
              >
                <Icon size={17} strokeWidth={2} />
                <span
                  className={`absolute -right-1 -top-1 h-2.5 w-2.5 rounded-full ring-2 ${
                    isDark
                      ? "bg-emerald-400 ring-[#0d2240]"
                      : "bg-emerald-500 ring-white"
                  }`}
                />
              </div>

              <span
                className={`mt-1.5 whitespace-nowrap rounded-md px-1.5 py-0.5 text-[10px] font-semibold ${
                  isDark
                    ? "bg-[#06101f]/85 text-slate-300"
                    : "bg-white/90 text-slate-700 shadow-2xs"
                }`}
              >
                {node.label}
              </span>
            </div>
          </div>
        );
      })}
    </div>
  );
}
