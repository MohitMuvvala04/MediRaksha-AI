import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, X } from "lucide-react";

function ConfirmModalDialog({
  onClose,
  onConfirm,
  title,
  description,
  confirmLabel = "Confirm",
  tone = "primary",
  loading = false,
  showCommentField = false,
  commentRequired = false,
  commentLabel = "Review Comments",
  commentPlaceholder = "Enter comments...",
  minCommentLength = 2,
  children,
}) {
  const [comment, setComment] = useState("");
  const [validationError, setValidationError] = useState("");

  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.key === "Escape" && !loading) onClose?.();
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [loading, onClose]);

  const isDanger = tone === "danger";

  const handleConfirm = () => {
    const trimmed = comment.trim();
    if (
      showCommentField &&
      commentRequired &&
      trimmed.length < minCommentLength
    ) {
      setValidationError(
        `Please enter at least ${minCommentLength} characters before submitting.`
      );
      return;
    }
    setValidationError("");
    onConfirm?.(trimmed || null);
  };

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4"
      role="dialog"
      aria-modal="true"
      aria-label={title}
    >
      <div
        className="fixed inset-0 bg-slate-950/60 backdrop-blur-[2px]"
        onClick={() => !loading && onClose?.()}
      />

      <div className="mr-card animate-mr-scale relative z-10 w-full max-w-md overflow-hidden rounded-2xl shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-[var(--mr-border)] px-6 py-4">
          <div className="flex items-center gap-3">
            <div
              className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-xl ${
                isDanger
                  ? "bg-red-50 text-red-600 dark:bg-red-500/15 dark:text-red-300"
                  : "bg-emerald-50 text-emerald-600 dark:bg-emerald-500/15 dark:text-emerald-300"
              }`}
            >
              {isDanger ? (
                <AlertTriangle size={20} />
              ) : (
                <CheckCircle2 size={20} />
              )}
            </div>
            <div>
              <h3 className="text-base font-bold text-slate-900 dark:text-white">
                {title}
              </h3>
              {description && (
                <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                  {description}
                </p>
              )}
            </div>
          </div>

          <button
            type="button"
            disabled={loading}
            onClick={onClose}
            aria-label="Close modal"
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-100 hover:text-slate-600 dark:hover:bg-white/10 dark:hover:text-white"
          >
            <X size={18} />
          </button>
        </div>

        <div className="space-y-4 px-6 py-5">
          {children}

          {showCommentField && (
            <div>
              <label
                htmlFor="modal-review-comments"
                className="mb-1.5 block text-xs font-semibold text-slate-700 dark:text-slate-200"
              >
                {commentLabel}{" "}
                {commentRequired ? (
                  <span className="text-red-600 dark:text-red-400">*</span>
                ) : (
                  <span className="font-normal text-slate-400">(optional)</span>
                )}
              </label>

              <textarea
                id="modal-review-comments"
                rows={3}
                maxLength={1000}
                value={comment}
                onChange={(e) => {
                  setComment(e.target.value);
                  if (validationError) setValidationError("");
                }}
                placeholder={commentPlaceholder}
                className="mr-input w-full rounded-xl px-3.5 py-2.5 text-sm"
              />

              {validationError && (
                <p className="mt-1.5 text-xs font-medium text-red-600 dark:text-red-400">
                  {validationError}
                </p>
              )}
            </div>
          )}
        </div>

        <div className="flex items-center justify-end gap-2.5 border-t border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] px-6 py-3.5">
          <button
            type="button"
            disabled={loading}
            onClick={onClose}
            className="mr-btn-secondary rounded-xl px-4 py-2 text-sm font-semibold disabled:opacity-50"
          >
            Cancel
          </button>

          <button
            type="button"
            disabled={loading}
            onClick={handleConfirm}
            className={`rounded-xl px-4 py-2 text-sm font-semibold text-white shadow-xs transition disabled:opacity-50 ${
              isDanger
                ? "bg-red-600 hover:bg-red-700"
                : "bg-blue-600 hover:bg-blue-700"
            }`}
          >
            {loading ? "Processing..." : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

export default function ConfirmModal({ open, ...props }) {
  if (!open) return null;
  return <ConfirmModalDialog {...props} />;
}
