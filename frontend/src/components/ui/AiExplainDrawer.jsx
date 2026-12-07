import { useEffect, useState } from "react";
import { RefreshCw, Sparkles, AlertCircle } from "lucide-react";
import api from "../../services/api";
import SlideOverDrawer from "./SlideOverDrawer";

/**
 * Reusable theme-aware drawer calling POST /api/ai/explain.
 */
export default function AiExplainDrawer({
  open,
  onClose,
  title,
  subtitle,
  badge,
  explainPayload,
  details = [],
}) {
  const [explanation, setExplanation] = useState("");
  const [source, setSource] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!open || !explainPayload) return;

    let cancelled = false;

    const fetchExplanation = async () => {
      setLoading(true);
      setError("");
      setExplanation("");
      setSource("");

      try {
        const res = await api.post("/api/ai/explain", explainPayload);
        if (cancelled) return;
        setExplanation(
          res.data?.explanation ||
            res.data?.answer ||
            res.data?.message ||
            "No explanation returned."
        );
        setSource(res.data?.source || "");
      } catch (err) {
        if (cancelled) return;
        setError(
          err.response?.data?.detail ||
            "Unable to generate AI explanation for this record."
        );
      } finally {
        if (!cancelled) setLoading(false);
      }
    };

    fetchExplanation();

    return () => {
      cancelled = true;
    };
  }, [open, explainPayload]);

  return (
    <SlideOverDrawer
      open={open}
      onClose={onClose}
      title={title}
      subtitle={subtitle}
      badge={badge}
    >
      <div className="space-y-6">
        {details.length > 0 && (
          <div>
            <h3 className="mb-3 text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
              Record Snapshot
            </h3>
            <dl className="grid grid-cols-2 gap-3">
              {details.map((item) => (
                <div
                  key={item.label}
                  className="mr-card-subtle rounded-xl p-3"
                >
                  <dt className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                    {item.label}
                  </dt>
                  <dd className="num-tabular mt-1 text-sm font-semibold text-slate-900 dark:text-white">
                    {item.value ?? "—"}
                  </dd>
                </div>
              ))}
            </dl>
          </div>
        )}

        <div className="rounded-2xl border border-blue-100 bg-blue-50/70 p-4 dark:border-blue-400/25 dark:bg-blue-500/10">
          <div className="mb-3 flex items-center justify-between gap-2">
            <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-blue-800 dark:text-cyan-300">
              <Sparkles size={14} className="text-blue-600 dark:text-cyan-400" />
              AI Operational Explanation
            </div>
            {source && (
              <span className="rounded-full bg-white px-2.5 py-0.5 text-[10px] font-semibold text-blue-700 ring-1 ring-blue-200 dark:bg-[#08162b] dark:text-cyan-200 dark:ring-blue-400/30">
                {source}
              </span>
            )}
          </div>

          {loading ? (
            <div className="flex items-center gap-2.5 py-6 text-sm text-blue-700 dark:text-cyan-300">
              <RefreshCw size={16} className="animate-spin" />
              Analyzing supply-chain context...
            </div>
          ) : error ? (
            <div className="flex items-start gap-2 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-300">
              <AlertCircle size={15} className="mt-0.5 shrink-0" />
              <span>{error}</span>
            </div>
          ) : (
            <p className="whitespace-pre-wrap text-sm leading-6 text-slate-700 dark:text-slate-200">
              {explanation}
            </p>
          )}
        </div>
      </div>
    </SlideOverDrawer>
  );
}
