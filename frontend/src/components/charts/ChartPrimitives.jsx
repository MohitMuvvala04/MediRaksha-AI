import { useId, useMemo, useState } from "react";
import {
  ResponsiveContainer,
  PieChart,
  Pie,
  Cell,
  Tooltip,
} from "recharts";
import { formatNumber } from "../../utils/formatters";
import {
  SEVERITY_PALETTE,
  resolveToneKey,
  useChartTheme,
} from "./chartTheme";

/**
 * Reusable SVG gradients and restrained 3D drop-shadow filters for Recharts.
 */
export function ChartSvgDefs({ prefix }) {
  return (
    <defs>
      <filter
        id={`${prefix}-bar-shadow`}
        x="-10%"
        y="-10%"
        width="120%"
        height="130%"
      >
        <feDropShadow
          dx="0"
          dy="3"
          stdDeviation="2.5"
          floodColor="#020617"
          floodOpacity="0.18"
        />
      </filter>

      <filter
        id={`${prefix}-donut-shadow`}
        x="-15%"
        y="-15%"
        width="130%"
        height="135%"
      >
        <feDropShadow
          dx="0"
          dy="6"
          stdDeviation="5"
          floodColor="#020617"
          floodOpacity="0.22"
        />
      </filter>

      {Object.entries(SEVERITY_PALETTE).map(([key, tones]) => (
        <g key={key}>
          <linearGradient id={`${prefix}-v-${key}`} x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor={tones.light} stopOpacity={0.98} />
            <stop offset="55%" stopColor={tones.solid} stopOpacity={0.96} />
            <stop offset="100%" stopColor={tones.dark} stopOpacity={0.95} />
          </linearGradient>

          <linearGradient id={`${prefix}-h-${key}`} x1="0" y1="0" x2="1" y2="0">
            <stop offset="0%" stopColor={tones.dark} stopOpacity={0.94} />
            <stop offset="50%" stopColor={tones.solid} stopOpacity={0.96} />
            <stop offset="100%" stopColor={tones.light} stopOpacity={1} />
          </linearGradient>

          <linearGradient id={`${prefix}-d-${key}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor={tones.light} stopOpacity={1} />
            <stop offset="55%" stopColor={tones.solid} stopOpacity={0.98} />
            <stop offset="100%" stopColor={tones.dark} stopOpacity={0.96} />
          </linearGradient>
        </g>
      ))}
    </defs>
  );
}

function DonutTooltip({ active, payload, unitLabel }) {
  if (!active || !payload || payload.length === 0) return null;
  const entry = payload[0];
  const color = entry?.payload?.color || "#3b82f6";
  const pct = entry?.payload?.percentage;

  return (
    <div className="mr-tooltip rounded-xl px-3.5 py-2.5 text-xs">
      <p className="font-bold text-slate-900 dark:text-white">{entry?.name}</p>
      <div className="mt-1.5 flex items-center gap-2 text-slate-600 dark:text-slate-300">
        <span
          className="h-2.5 w-2.5 rounded-full"
          style={{ backgroundColor: color }}
        />
        <span className="num-tabular font-bold text-slate-900 dark:text-white">
          {formatNumber(entry?.value ?? 0)}
        </span>
        <span>{entry?.payload?.unitLabel || unitLabel}</span>
        {pct !== undefined && (
          <span className="num-tabular rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-[#112748] dark:text-cyan-200">
            {pct}%
          </span>
        )}
      </div>
      {entry?.payload?.extra && (
        <p className="mt-1 text-[11px] text-slate-500 dark:text-slate-400">
          {entry.payload.extra}
        </p>
      )}
    </div>
  );
}

/**
 * 3D-inspired, mathematically accurate donut chart with layered bevel depth,
 * gradient slices, interactive segment spotlighting, and dynamic center KPI readout.
 */
export function EnterpriseDonutChart({
  data = [],
  total: explicitTotal,
  centerLabel = "Total",
  unitLabel = "Records",
  height = 240,
  emptyMessage = "No live chart records available.",
}) {
  const uid = useId().replace(/:/g, "");
  const theme = useChartTheme();
  const [activeIndex, setActiveIndex] = useState(null);

  const computedTotal = useMemo(() => {
    if (explicitTotal !== undefined && explicitTotal !== null) {
      return Number(explicitTotal || 0);
    }
    return data.reduce((sum, item) => sum + Number(item.value || 0), 0);
  }, [data, explicitTotal]);

  const enrichedData = useMemo(
    () =>
      data.map((item) => ({
        ...item,
        toneKey: item.tone || resolveToneKey(item.color),
        percentage:
          computedTotal > 0
            ? Math.round((Number(item.value || 0) / computedTotal) * 100)
            : 0,
      })),
    [data, computedTotal]
  );

  if (enrichedData.length === 0) {
    return (
      <div
        className="flex items-center justify-center rounded-xl border border-dashed border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-xs font-medium text-slate-400"
        style={{ height }}
      >
        {emptyMessage}
      </div>
    );
  }

  const activeItem =
    activeIndex !== null && enrichedData[activeIndex]
      ? enrichedData[activeIndex]
      : null;

  return (
    <div className="min-w-0">
      <div className="relative w-full min-w-0" style={{ height }}>
        <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
          <PieChart>
            <ChartSvgDefs prefix={`donut-${uid}`} />

            {/* Subtle 3D outer & inner bevel rings */}
            <Pie
              data={[{ name: "ring", value: 1 }]}
              dataKey="value"
              cx="50%"
              cy="50%"
              innerRadius={58}
              outerRadius={99}
              fill={theme.ringBevel}
              stroke="none"
              isAnimationActive={false}
              tooltipType="none"
              style={{ pointerEvents: "none" }}
            />

            <Pie
              data={enrichedData}
              dataKey="value"
              nameKey="name"
              cx="50%"
              cy="50%"
              innerRadius={64}
              outerRadius={94}
              paddingAngle={3}
              cornerRadius={6}
              stroke={theme.sliceStroke}
              strokeWidth={2}
              isAnimationActive={!theme.reducedMotion}
              animationDuration={theme.animDuration}
              style={{ filter: `url(#donut-${uid}-donut-shadow)` }}
              onMouseEnter={(_, idx) => setActiveIndex(idx)}
              onMouseLeave={() => setActiveIndex(null)}
            >
              {enrichedData.map((entry, idx) => {
                const isDimmed = activeIndex !== null && activeIndex !== idx;
                return (
                  <Cell
                    key={entry.name}
                    fill={`url(#donut-${uid}-d-${entry.toneKey})`}
                    fillOpacity={isDimmed ? 0.42 : 1}
                    style={{
                      transition: theme.reducedMotion
                        ? "none"
                        : "fill-opacity 180ms ease, transform 180ms ease",
                      cursor: "pointer",
                    }}
                  />
                );
              })}
            </Pie>

            <Tooltip content={<DonutTooltip unitLabel={unitLabel} />} />
          </PieChart>
        </ResponsiveContainer>

        {/* Dynamic Center KPI Readout */}
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center px-6 text-center">
          <span className="num-tabular text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            {formatNumber(activeItem ? activeItem.value : computedTotal)}
          </span>
          <span className="mt-0.5 max-w-[110px] truncate text-[11px] font-semibold text-slate-500 dark:text-slate-300">
            {activeItem
              ? `${activeItem.name} (${activeItem.percentage}%)`
              : centerLabel}
          </span>
        </div>
      </div>

      {/* Synchronized Interactive Legend */}
      <div className="mt-3 grid grid-cols-2 gap-2">
        {enrichedData.map((item, idx) => {
          const isHighlighted = activeIndex === idx;
          return (
            <div
              key={item.name}
              onMouseEnter={() => setActiveIndex(idx)}
              onMouseLeave={() => setActiveIndex(null)}
              className={`mr-card-subtle flex cursor-pointer items-center justify-between rounded-xl px-3 py-2 transition ${
                isHighlighted
                  ? "!border-blue-400/60 bg-blue-50/70 dark:bg-blue-500/15"
                  : ""
              }`}
            >
              <div className="flex min-w-0 items-center gap-2">
                <span
                  className="h-2.5 w-2.5 shrink-0 rounded-full shadow-2xs"
                  style={{ backgroundColor: item.color }}
                />
                <span className="truncate text-xs font-medium text-slate-700 dark:text-slate-200">
                  {item.name}
                </span>
              </div>
              <span className="num-tabular ml-2 shrink-0 text-xs font-bold text-slate-900 dark:text-white">
                {formatNumber(item.value)}{" "}
                <span className="font-normal text-slate-400">
                  ({item.percentage}%)
                </span>
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
