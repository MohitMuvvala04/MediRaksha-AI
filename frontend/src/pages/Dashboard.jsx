import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import {
  Building2,
  Pill,
  Package,
  AlertTriangle,
  Clock,
  Truck,
  ShoppingCart,
  RefreshCw,
  Activity,
  TrendingUp,
  ShieldCheck,
  ArrowUpRight,
  Sparkles,
  CheckCircle2,
  Database,
} from "lucide-react";
import {
  ResponsiveContainer,
  Tooltip,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Cell,
} from "recharts";

import api from "../services/api";
import PageHeader from "../components/ui/PageHeader";
import KpiCard from "../components/ui/KpiCard";
import { ErrorBanner, PageSkeleton } from "../components/ui/Feedback";
import FacilityVisualsSection from "../components/media/FacilityVisualsSection";
import {
  ChartSvgDefs,
  EnterpriseDonutChart,
} from "../components/charts/ChartPrimitives";
import { resolveToneKey, useChartTheme } from "../components/charts/chartTheme";
import { formatNumber, formatRoleLabel } from "../utils/formatters";
import { CLINICAL_SUPPLY_ROLES, hasRole } from "../utils/roles";
import { useAuth } from "../context/AuthContext";

const CHART_PALETTE = {
  red: "#dc2626",
  amber: "#f59e0b",
  emerald: "#10b981",
  blue: "#2563eb",
  navy: "#0f2744",
  slate: "#94a3b8",
};

function ChartCard({ title, subtitle, actionLabel, onAction, children }) {
  return (
    <div className="mr-card flex min-w-0 flex-col rounded-2xl p-5 hover:shadow-md sm:p-6">
      <div className="mb-4 flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h3 className="text-base font-bold text-slate-900 dark:text-white">
            {title}
          </h3>
          {subtitle && (
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              {subtitle}
            </p>
          )}
        </div>

        {actionLabel && onAction && (
          <button
            type="button"
            onClick={onAction}
            className="inline-flex shrink-0 items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-semibold text-blue-600 transition hover:bg-blue-50 hover:text-blue-700 dark:text-cyan-300 dark:hover:bg-blue-500/15"
          >
            <span>{actionLabel}</span>
            <ArrowUpRight size={13} />
          </button>
        )}
      </div>

      <div className="min-w-0 flex-1">{children}</div>
    </div>
  );
}

function SectionHeading({ icon: Icon, title, subtitle, actionLabel, onAction }) {
  return (
    <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
      <div className="flex items-center gap-3">
        <div className="mr-card flex h-9 w-9 items-center justify-center rounded-xl text-blue-600 dark:text-cyan-300">
          <Icon size={18} />
        </div>
        <div>
          <h2 className="text-base font-bold text-slate-900 dark:text-white sm:text-lg">
            {title}
          </h2>
          {subtitle && (
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {subtitle}
            </p>
          )}
        </div>
      </div>

      {actionLabel && onAction && (
        <button
          type="button"
          onClick={onAction}
          className="mr-btn-secondary inline-flex items-center gap-1 rounded-xl px-3 py-1.5 text-xs font-semibold"
        >
          <span>{actionLabel}</span>
          <ArrowUpRight size={13} />
        </button>
      )}
    </div>
  );
}

function CustomChartTooltip({ active, payload, label, unit = "Records" }) {
  if (!active || !payload || payload.length === 0) return null;

  const entry = payload[0];
  const displayName = entry?.name || label;
  const value = entry?.value ?? 0;
  const pct = entry?.payload?.percentage;

  return (
    <div className="mr-tooltip rounded-xl px-3.5 py-2.5 text-xs">
      <p className="font-semibold text-slate-900 dark:text-white">
        {displayName}
      </p>
      <div className="mt-1 flex items-center gap-2 text-slate-600 dark:text-slate-300">
        <span
          className="h-2.5 w-2.5 rounded-full"
          style={{
            backgroundColor:
              entry?.color || entry?.payload?.color || CHART_PALETTE.blue,
          }}
        />
        <span className="num-tabular font-bold text-slate-900 dark:text-white">
          {formatNumber(value)}
        </span>
        <span>{entry?.payload?.unitLabel || unit}</span>
        {pct !== undefined && (
          <span className="num-tabular rounded-md bg-slate-100 px-1.5 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-[#112748] dark:text-slate-300">
            {pct}%
          </span>
        )}
      </div>
    </div>
  );
}

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const chartTheme = useChartTheme();

  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [lastUpdated, setLastUpdated] = useState(null);

  const loadDashboardSummary = useCallback(async () => {
    const response = await api.get("/api/dashboard/summary");
    if (!response.data?.success) {
      throw new Error("Unable to load dashboard summary.");
    }
    return response.data;
  }, []);

  useEffect(() => {
    let active = true;

    loadDashboardSummary()
      .then((summary) => {
        if (!active) return;
        setData(summary);
        setError("");
        setLastUpdated(new Date());
      })
      .catch((err) => {
        if (!active) return;
        setError(
          err.response?.data?.detail ||
            err.message ||
            "Unable to connect to the backend."
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [loadDashboardSummary]);

  const handleRefresh = async () => {
    try {
      setError("");
      setRefreshing(true);
      const summary = await loadDashboardSummary();
      setData(summary);
      setLastUpdated(new Date());
    } catch (err) {
      setError(
        err.response?.data?.detail ||
          err.message ||
          "Unable to connect to the backend."
      );
    } finally {
      setRefreshing(false);
      setLoading(false);
    }
  };

  const overview = data?.overview;
  const stockout = data?.stockout_intelligence;
  const expiry = data?.expiry_intelligence;
  const redistribution = data?.redistribution;
  const procurement = data?.procurement;

  const isProcurementOfficer =
    data?.requested_by === "PROCUREMENT_OFFICER";
  const canAccessClinical = hasRole(user, CLINICAL_SUPPLY_ROLES);

  const totalStockoutRecords = useMemo(() => {
    if (stockout?.total_records !== undefined) {
      return Number(stockout.total_records || 0);
    }
    return (
      Number(stockout?.critical || 0) +
      Number(stockout?.warning || 0) +
      Number(stockout?.safe || 0) +
      Number(stockout?.no_demand || 0)
    );
  }, [stockout]);

  const stockoutChartData = useMemo(() => {
    const raw = [
      {
        name: "Critical",
        value: Number(stockout?.critical || 0),
        color: CHART_PALETTE.red,
      },
      {
        name: "Warning",
        value: Number(stockout?.warning || 0),
        color: CHART_PALETTE.amber,
      },
      {
        name: "Safe",
        value: Number(stockout?.safe || 0),
        color: CHART_PALETTE.emerald,
      },
      {
        name: "No Demand",
        value: Number(stockout?.no_demand || 0),
        color: CHART_PALETTE.slate,
      },
    ].filter((item) => item.value > 0);

    return raw.map((item) => ({
      ...item,
      percentage:
        totalStockoutRecords > 0
          ? Math.round((item.value / totalStockoutRecords) * 100)
          : 0,
    }));
  }, [stockout, totalStockoutRecords]);

  const totalExpiryBatches = useMemo(() => {
    return (
      Number(expiry?.high_risk_batches || 0) +
      Number(expiry?.medium_risk_batches || 0) +
      Number(expiry?.low_risk_batches || 0)
    );
  }, [expiry]);

  const expiryChartData = useMemo(() => {
    const raw = [
      {
        name: "High Risk",
        value: Number(expiry?.high_risk_batches || 0),
        color: CHART_PALETTE.red,
      },
      {
        name: "Medium Risk",
        value: Number(expiry?.medium_risk_batches || 0),
        color: CHART_PALETTE.amber,
      },
      {
        name: "Low Risk",
        value: Number(expiry?.low_risk_batches || 0),
        color: CHART_PALETTE.emerald,
      },
    ].filter((item) => item.value > 0);

    return raw.map((item) => ({
      ...item,
      percentage:
        totalExpiryBatches > 0
          ? Math.round((item.value / totalExpiryBatches) * 100)
          : 0,
    }));
  }, [expiry, totalExpiryBatches]);

  const operationsChartData = useMemo(
    () => [
      {
        name: "Pending Transfers",
        value: Number(redistribution?.pending_proposals || 0),
        color: CHART_PALETTE.amber,
        unitLabel: "Proposals",
        path: "/approvals",
      },
      {
        name: "Approved Transfers",
        value: Number(redistribution?.approved_proposals || 0),
        color: CHART_PALETTE.emerald,
        unitLabel: "Proposals",
        path: "/redistribution",
      },
      {
        name: "Medicines to Reorder",
        value: Number(procurement?.medicines_requiring_reorder || 0),
        color: CHART_PALETTE.blue,
        unitLabel: "Medicines",
        path: "/procurement",
      },
    ],
    [redistribution, procurement]
  );

  const riskExposureChartData = useMemo(
    () => [
      {
        name: "Critical Stockouts",
        value: Number(stockout?.critical || 0),
        color: CHART_PALETTE.red,
        unitLabel: "Records",
      },
      {
        name: "Warning Stock",
        value: Number(stockout?.warning || 0),
        color: CHART_PALETTE.amber,
        unitLabel: "Records",
      },
      {
        name: "High-Risk Expiry",
        value: Number(expiry?.high_risk_batches || 0),
        color: "#b91c1c",
        unitLabel: "Batches",
      },
      {
        name: "Med-Risk Expiry",
        value: Number(expiry?.medium_risk_batches || 0),
        color: "#d97706",
        unitLabel: "Batches",
      },
    ],
    [stockout, expiry]
  );

  const procurementChartData = useMemo(
    () => [
      {
        name: "Medicines Requiring Reorder",
        value: Number(procurement?.medicines_requiring_reorder || 0),
        color: CHART_PALETTE.amber,
        unitLabel: "Medicines",
      },
      {
        name: "Recommended Order Qty",
        value: Number(procurement?.total_recommended_order_quantity || 0),
        color: CHART_PALETTE.blue,
        unitLabel: "Units",
      },
    ],
    [procurement]
  );

  if (loading) {
    return <PageSkeleton cards={4} rows={5} />;
  }

  if (error && !data) {
    return (
      <ErrorBanner
        title="Dashboard Summary Unavailable"
        message={error}
        onRetry={handleRefresh}
      />
    );
  }

  return (
    <div className="space-y-8">
      {/* Executive Navy Header */}
      <PageHeader
        variant="hero"
        badge={
          <>
            <Activity size={13} />
            <span>Healthcare Supply Intelligence</span>
          </>
        }
        title="Executive Operations Overview"
        subtitle={`Real-time medicine availability, stockout exposure, batch expiry risk, and supply operations across ${data?.region || "Vijayawada - NTR District"}.`}
        actions={
          <>
            <button
              type="button"
              onClick={() => navigate("/chatbot")}
              className="inline-flex items-center gap-2 rounded-xl border border-blue-400/30 bg-blue-500/20 px-4 py-2.5 text-sm font-semibold text-blue-100 transition hover:bg-blue-500/30"
            >
              <Sparkles size={15} />
              <span>AI Assistant</span>
            </button>

            <button
              type="button"
              onClick={handleRefresh}
              disabled={refreshing}
              className="inline-flex items-center gap-2 rounded-xl border border-white/20 bg-white/10 px-4 py-2.5 text-sm font-semibold text-white backdrop-blur-xs transition hover:bg-white/20 disabled:opacity-60"
            >
              <RefreshCw
                size={15}
                className={refreshing ? "animate-spin" : ""}
              />
              <span>{refreshing ? "Refreshing..." : "Refresh Data"}</span>
            </button>
          </>
        }
        meta={
          <>
            <span className="inline-flex items-center gap-1.5">
              <ShieldCheck size={14} className="text-blue-400" />
              Role: {formatRoleLabel(data?.requested_by || user?.role)}
            </span>
            <span className="hidden text-white/30 sm:inline">•</span>
            <span className="inline-flex items-center gap-1.5">
              <Database size={14} className="text-blue-400" />
              Source: {data?.data_source || "PostgreSQL"}
            </span>
            <span className="hidden text-white/30 sm:inline">•</span>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-medium text-emerald-300">
              <CheckCircle2 size={12} />
              {data?.simulation_mode ? "Simulation Mode Active" : "Live Mode"}
            </span>
            {lastUpdated && (
              <>
                <span className="hidden text-white/30 sm:inline">•</span>
                <span className="num-tabular text-slate-300">
                  Synced{" "}
                  {lastUpdated.toLocaleTimeString("en-IN", {
                    hour: "2-digit",
                    minute: "2-digit",
                  })}
                </span>
              </>
            )}
          </>
        }
      />

      {error && (
        <ErrorBanner
          title="Refresh Warning"
          message={error}
          onRetry={handleRefresh}
        />
      )}

      {/* PROCUREMENT OFFICER SPECIFIC VIEW */}
      {isProcurementOfficer ? (
        <div className="space-y-6">
          <div className="rounded-2xl border border-blue-200/80 bg-blue-50/70 p-5 dark:border-blue-400/25 dark:bg-blue-500/10">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div className="flex items-center gap-3.5">
                <div className="flex h-11 w-11 items-center justify-center rounded-xl bg-blue-600 text-white shadow-xs">
                  <ShoppingCart size={20} />
                </div>
                <div>
                  <h2 className="text-base font-bold text-slate-900 dark:text-white">
                    Procurement Officer Command
                  </h2>
                  <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300">
                    Focused replenishment metrics and reorder priorities for{" "}
                    {data?.region}.
                  </p>
                </div>
              </div>

              <button
                type="button"
                onClick={() => navigate("/procurement")}
                className="inline-flex items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white transition hover:bg-blue-700"
              >
                <span>Open Procurement Plan</span>
                <ArrowUpRight size={14} />
              </button>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
            <KpiCard
              title="Recommended Order Quantity"
              value={procurement?.total_recommended_order_quantity}
              subtitle="Click to review item-level order quantities"
              icon={ShoppingCart}
              tone="blue"
              onClick={() => navigate("/procurement")}
            />

            <KpiCard
              title="Medicines Requiring Reorder"
              value={procurement?.medicines_requiring_reorder}
              subtitle="Items currently flagged REORDER_NOW"
              icon={Pill}
              tone="amber"
              onClick={() => navigate("/procurement")}
            />
          </div>

          <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
            <ChartCard
              title="Procurement Replenishment Summary"
              subtitle="Live reorder count vs total recommended units"
              actionLabel="View Procurement"
              onAction={() => navigate("/procurement")}
            >
              <div className="h-[260px] w-full min-w-0">
                <ResponsiveContainer width="100%" height="100%" minWidth={0} debounce={50}>
                  <BarChart
                    data={procurementChartData}
                    margin={{ top: 14, right: 20, left: 0, bottom: 8 }}
                  >
                    <ChartSvgDefs prefix="dash-proc" />
                    <CartesianGrid
                      strokeDasharray="3 3"
                      vertical={false}
                      stroke={chartTheme.gridColor}
                    />
                    <XAxis
                      dataKey="name"
                      tick={{ fontSize: 12, fill: chartTheme.strongTickColor }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <YAxis
                      allowDecimals={false}
                      tick={{ fontSize: 12, fill: chartTheme.tickColor }}
                      axisLine={false}
                      tickLine={false}
                    />
                    <Tooltip
                      content={<CustomChartTooltip />}
                      cursor={{ fill: chartTheme.cursorFill }}
                    />
                    <Bar
                      dataKey="value"
                      radius={[10, 10, 0, 0]}
                      maxBarSize={72}
                      isAnimationActive={!chartTheme.reducedMotion}
                      animationDuration={chartTheme.animDuration}
                      style={{ filter: "url(#dash-proc-bar-shadow)" }}
                    >
                      {procurementChartData.map((entry) => (
                        <Cell
                          key={entry.name}
                          fill={`url(#dash-proc-v-${resolveToneKey(entry.color)})`}
                        />
                      ))}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </ChartCard>

            <ChartCard
              title="Quick Navigation"
              subtitle="Authorized supply-chain workspaces for your role"
            >
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {[
                  {
                    label: "Procurement Queue",
                    desc: "Review reorder points & safety stock",
                    path: "/procurement",
                    icon: ShoppingCart,
                  },
                  {
                    label: "Demand Forecasting",
                    desc: "Inspect 30-day model projections",
                    path: "/forecasting",
                    icon: TrendingUp,
                  },
                  {
                    label: "Inventory Ledger",
                    desc: "Check facility batch availability",
                    path: "/inventory",
                    icon: Package,
                  },
                  {
                    label: "AI Assistant",
                    desc: "Ask questions about reorder needs",
                    path: "/chatbot",
                    icon: Sparkles,
                  },
                ].map((item) => {
                  const Icon = item.icon;
                  return (
                    <button
                      key={item.path}
                      type="button"
                      onClick={() => navigate(item.path)}
                      className="mr-card-subtle flex items-start gap-3 rounded-xl p-4 text-left transition hover:border-blue-400/50 hover:bg-blue-50/60 dark:hover:bg-blue-500/10"
                    >
                      <div className="mr-card flex h-9 w-9 shrink-0 items-center justify-center rounded-lg text-blue-600 dark:text-cyan-300">
                        <Icon size={17} />
                      </div>
                      <div className="min-w-0">
                        <p className="text-sm font-semibold text-slate-900 dark:text-white">
                          {item.label}
                        </p>
                        <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                          {item.desc}
                        </p>
                      </div>
                    </button>
                  );
                })}
              </div>
            </ChartCard>
          </div>
        </div>
      ) : (
        <>
          {/* INVENTORY OVERVIEW */}
          <section>
            <SectionHeading
              icon={Package}
              title="Inventory Overview"
              subtitle="District-wide healthcare network footprint"
              actionLabel="Open Inventory"
              onAction={() => navigate("/inventory")}
            />

            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-3">
              <KpiCard
                title="Total Facilities"
                value={overview?.total_facilities}
                subtitle="Active hospitals, PHCs & warehouses"
                icon={Building2}
                tone="navy"
                onClick={() => navigate("/inventory")}
              />

              <KpiCard
                title="Total Medicines"
                value={overview?.total_medicines}
                subtitle="Tracked essential medicine SKUs"
                icon={Pill}
                tone="blue"
                onClick={() => navigate("/inventory")}
              />

              <KpiCard
                title="Total Inventory Units"
                value={overview?.total_inventory_units}
                subtitle="Aggregate available stock units"
                icon={Package}
                tone="emerald"
                onClick={() => navigate("/inventory")}
              />
            </div>
          </section>

          {/* STOCKOUT INTELLIGENCE */}
          <section>
            <SectionHeading
              icon={AlertTriangle}
              title="Stockout Intelligence"
              subtitle="Predictive depletion horizons across facility-medicine pairs"
              actionLabel={canAccessClinical ? "Analyze Stockouts" : undefined}
              onAction={canAccessClinical ? () => navigate("/stockouts") : undefined}
            />

            <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 xl:grid-cols-4">
              <KpiCard
                title="Critical Stockouts"
                value={stockout?.critical}
                subtitle="Under 7 days of remaining supply"
                icon={AlertTriangle}
                tone="red"
                onClick={canAccessClinical ? () => navigate("/stockouts") : undefined}
              />

              <KpiCard
                title="Warning Stock"
                value={stockout?.warning}
                subtitle="7–14 days remaining buffer"
                icon={Clock}
                tone="amber"
                onClick={canAccessClinical ? () => navigate("/stockouts") : undefined}
              />

              <KpiCard
                title="Safe Levels"
                value={stockout?.safe}
                subtitle="More than 14 days of supply"
                icon={ShieldCheck}
                tone="emerald"
                onClick={canAccessClinical ? () => navigate("/stockouts") : undefined}
              />

              <KpiCard
                title="No Active Demand"
                value={stockout?.no_demand}
                subtitle="Zero recent consumption recorded"
                icon={Pill}
                tone="slate"
                onClick={canAccessClinical ? () => navigate("/stockouts") : undefined}
              />
            </div>
          </section>

          {/* EXPIRY & OPERATIONAL KPI STRIP */}
          <div className="grid grid-cols-1 gap-8 xl:grid-cols-2">
            {/* EXPIRY INTELLIGENCE */}
            <section>
              <SectionHeading
                icon={Clock}
                title="Expiry Intelligence"
                subtitle="Batch shelf-life exposure and predicted wastage"
                actionLabel={canAccessClinical ? "Manage Expiry" : undefined}
                onAction={canAccessClinical ? () => navigate("/expiry") : undefined}
              />

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <KpiCard
                  title="High-Risk Batches"
                  value={expiry?.high_risk_batches}
                  subtitle="Immediate transfer or use needed"
                  icon={AlertTriangle}
                  tone="red"
                  onClick={canAccessClinical ? () => navigate("/expiry") : undefined}
                />

                <KpiCard
                  title="Medium-Risk Batches"
                  value={expiry?.medium_risk_batches}
                  subtitle="Approaching expiry threshold"
                  icon={Clock}
                  tone="amber"
                  onClick={canAccessClinical ? () => navigate("/expiry") : undefined}
                />

                <KpiCard
                  title="Low-Risk Batches"
                  value={expiry?.low_risk_batches}
                  subtitle="Healthy remaining shelf life"
                  icon={ShieldCheck}
                  tone="emerald"
                  onClick={canAccessClinical ? () => navigate("/expiry") : undefined}
                />

                <KpiCard
                  title="Predicted Expiry Waste"
                  value={expiry?.predicted_expiry_waste_units}
                  subtitle="Estimated units at risk of expiry"
                  suffix="units"
                  icon={Package}
                  tone="navy"
                  onClick={canAccessClinical ? () => navigate("/expiry") : undefined}
                />
              </div>
            </section>

            {/* OPERATIONAL SUMMARY */}
            <section>
              <SectionHeading
                icon={TrendingUp}
                title="Operational Pipeline"
                subtitle="Redistribution approvals and procurement orders"
                actionLabel="View Procurement"
                onAction={() => navigate("/procurement")}
              />

              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                <KpiCard
                  title="Pending Transfers"
                  value={redistribution?.pending_proposals}
                  subtitle="Awaiting district authorization"
                  icon={Truck}
                  tone="amber"
                  onClick={canAccessClinical ? () => navigate("/approvals") : undefined}
                />

                <KpiCard
                  title="Approved Transfers"
                  value={redistribution?.approved_proposals}
                  subtitle="Authorized inter-facility moves"
                  icon={CheckCircle2}
                  tone="emerald"
                  onClick={canAccessClinical ? () => navigate("/redistribution") : undefined}
                />

                <KpiCard
                  title="Recommended Order Qty"
                  value={procurement?.total_recommended_order_quantity}
                  subtitle="Suggested replenishment volume"
                  suffix="units"
                  icon={ShoppingCart}
                  tone="blue"
                  onClick={() => navigate("/procurement")}
                />

                <KpiCard
                  title="Medicines to Reorder"
                  value={procurement?.medicines_requiring_reorder}
                  subtitle="Flagged for immediate procurement"
                  icon={Pill}
                  tone="red"
                  onClick={() => navigate("/procurement")}
                />
              </div>
            </section>
          </div>

          {/* ANALYTICS & VISUAL INTELLIGENCE */}
          <section className="space-y-5">
            <div>
              <h2 className="text-lg font-bold tracking-tight text-slate-900 dark:text-white sm:text-xl">
                Analytics & Visual Intelligence
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400 sm:text-sm">
                Interactive risk distributions and operational pipeline indicators
                sourced from PostgreSQL.
              </p>
            </div>

            <div className="grid grid-cols-1 gap-5 xl:grid-cols-2">
              {/* STOCKOUT DONUT */}
              <ChartCard
                title="Stockout Risk Distribution"
                subtitle="Share of monitored medicine-facility records by risk tier"
                actionLabel={canAccessClinical ? "Explore Stockouts" : undefined}
                onAction={canAccessClinical ? () => navigate("/stockouts") : undefined}
              >
                <EnterpriseDonutChart
                  data={stockoutChartData}
                  total={totalStockoutRecords}
                  centerLabel="Total Records"
                  unitLabel="Records"
                  height={240}
                />
              </ChartCard>

              {/* EXPIRY DONUT */}
              <ChartCard
                title="Expiry Risk Distribution"
                subtitle="Batch exposure grouped by remaining shelf-life tier"
                actionLabel={canAccessClinical ? "Explore Expiry" : undefined}
                onAction={canAccessClinical ? () => navigate("/expiry") : undefined}
              >
                <EnterpriseDonutChart
                  data={expiryChartData}
                  total={totalExpiryBatches}
                  centerLabel="Total Batches"
                  unitLabel="Batches"
                  height={240}
                />
              </ChartCard>

              {/* OPERATIONAL PIPELINE CHART */}
              <ChartCard
                title="Operational Action Pipeline"
                subtitle="Active redistribution transfers and reorder triggers"
                actionLabel={canAccessClinical ? "Review Approvals" : "Open Procurement"}
                onAction={() =>
                  navigate(canAccessClinical ? "/approvals" : "/procurement")
                }
              >
                <div className="h-[260px] w-full min-w-0">
                  <ResponsiveContainer
                    width="100%"
                    height="100%"
                    minWidth={0}
                    debounce={50}
                  >
                    <BarChart
                      data={operationsChartData}
                      margin={{ top: 14, right: 20, left: 0, bottom: 10 }}
                    >
                      <ChartSvgDefs prefix="dash-ops" />
                      <CartesianGrid
                        strokeDasharray="3 3"
                        vertical={false}
                        stroke={chartTheme.gridColor}
                      />
                      <XAxis
                        dataKey="name"
                        tick={{ fontSize: 11, fill: chartTheme.strongTickColor }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <YAxis
                        allowDecimals={false}
                        tick={{ fontSize: 12, fill: chartTheme.tickColor }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip
                        content={<CustomChartTooltip />}
                        cursor={{ fill: chartTheme.cursorFill }}
                      />
                      <Bar
                        dataKey="value"
                        radius={[10, 10, 0, 0]}
                        maxBarSize={64}
                        isAnimationActive={!chartTheme.reducedMotion}
                        animationDuration={chartTheme.animDuration}
                        style={{ filter: "url(#dash-ops-bar-shadow)", cursor: "pointer" }}
                        onClick={(entry) => entry?.path && navigate(entry.path)}
                      >
                        {operationsChartData.map((entry) => (
                          <Cell
                            key={entry.name}
                            fill={`url(#dash-ops-v-${resolveToneKey(entry.color)})`}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>

              {/* RISK EXPOSURE COMPARISON */}
              <ChartCard
                title="Risk Severity Breakdown"
                subtitle="Side-by-side comparison of critical and warning exposures"
                actionLabel="Ask AI Copilot"
                onAction={() => navigate("/chatbot")}
              >
                <div className="h-[260px] w-full min-w-0">
                  <ResponsiveContainer
                    width="100%"
                    height="100%"
                    minWidth={0}
                    debounce={50}
                  >
                    <BarChart
                      data={riskExposureChartData}
                      layout="vertical"
                      margin={{ top: 8, right: 24, left: 10, bottom: 8 }}
                    >
                      <ChartSvgDefs prefix="dash-risk" />
                      <CartesianGrid
                        strokeDasharray="3 3"
                        horizontal={false}
                        stroke={chartTheme.gridColor}
                      />
                      <XAxis
                        type="number"
                        allowDecimals={false}
                        tick={{ fontSize: 11, fill: chartTheme.tickColor }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <YAxis
                        type="category"
                        dataKey="name"
                        width={118}
                        tick={{
                          fontSize: 11,
                          fill: chartTheme.strongTickColor,
                          fontWeight: 500,
                        }}
                        axisLine={false}
                        tickLine={false}
                      />
                      <Tooltip
                        content={<CustomChartTooltip />}
                        cursor={{ fill: chartTheme.cursorFill }}
                      />
                      <Bar
                        dataKey="value"
                        radius={[0, 10, 10, 0]}
                        maxBarSize={28}
                        isAnimationActive={!chartTheme.reducedMotion}
                        animationDuration={chartTheme.animDuration}
                        style={{ filter: "url(#dash-risk-bar-shadow)" }}
                      >
                        {riskExposureChartData.map((entry) => (
                          <Cell
                            key={entry.name}
                            fill={`url(#dash-risk-h-${resolveToneKey(entry.color)})`}
                          />
                        ))}
                      </Bar>
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </ChartCard>
            </div>
          </section>
        </>
      )}

      {/* Compact Healthcare Facility & Category Visuals */}
      <FacilityVisualsSection />
    </div>
  );
}
