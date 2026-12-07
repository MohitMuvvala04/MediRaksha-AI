import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  CheckCircle2,
  Info,
  Mail,
  RefreshCw,
} from "lucide-react";

import api from "../services/api";
import AuthSplitLayout from "../components/login/AuthSplitLayout";
import { extractAuthError, isValidEmail } from "../utils/authValidation";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setResult(null);

    const normalizedEmail = email.trim().toLowerCase();
    if (!isValidEmail(normalizedEmail)) {
      setError("Please enter a valid registered email address.");
      return;
    }

    setLoading(true);
    try {
      const response = await api.post("/api/auth/forgot-password", {
        email: normalizedEmail,
      });

      setResult({
        message:
          response.data?.message ||
          "If an account exists with this email, password reset instructions have been sent.",
        emailDispatched: response.data?.email_dispatched !== false,
      });
    } catch (err) {
      setError(
        extractAuthError(
          err,
          "Unable to process password reset request. Please try again later."
        )
      );
    } finally {
      setLoading(false);
    }
  };

  return (
    <AuthSplitLayout>
      <div className="mr-card relative overflow-hidden rounded-2xl p-7 shadow-xl sm:p-9">
        <div className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-blue-600 via-cyan-500 to-blue-600" />

        <div className="mb-6">
          <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            Reset your password
          </h2>
          <p className="mt-1.5 text-sm text-slate-500 dark:text-slate-400">
            Enter your registered staff email address and we will send you a
            single-use reset link valid for 20 minutes.
          </p>
        </div>

        {error && (
          <div
            role="alert"
            className="mb-5 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3.5 text-sm text-red-700 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-300"
          >
            <AlertTriangle size={17} className="mt-0.5 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {result ? (
          <div className="space-y-4">
            <div
              role="status"
              className="flex items-start gap-3 rounded-xl border border-emerald-200 bg-emerald-50 p-4 text-sm text-emerald-800 dark:border-emerald-500/30 dark:bg-emerald-500/15 dark:text-emerald-200"
            >
              <CheckCircle2 size={18} className="mt-0.5 shrink-0" />
              <div className="space-y-1">
                <p className="font-semibold">Request processed</p>
                <p className="text-xs leading-relaxed opacity-90">
                  {result.message}
                </p>
              </div>
            </div>

            {!result.emailDispatched && (
              <div className="flex items-start gap-2.5 rounded-xl border border-amber-200 bg-amber-50 p-3.5 text-xs text-amber-800 dark:border-amber-500/30 dark:bg-amber-500/15 dark:text-amber-200">
                <Info size={16} className="mt-0.5 shrink-0" />
                <span>
                  Outbound email delivery is currently in local console mode
                  because no SMTP provider is configured on the backend server.
                </span>
              </div>
            )}

            <Link
              to="/login"
              className="mr-btn-secondary flex w-full items-center justify-center gap-2 rounded-xl py-3 text-sm font-semibold"
            >
              <ArrowLeft size={16} />
              <span>Back to Sign In</span>
            </Link>
          </div>
        ) : (
          <form onSubmit={handleSubmit} className="space-y-5" noValidate>
            <div>
              <label
                htmlFor="forgot-email"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Registered Email Address
              </label>
              <div className="relative">
                <Mail
                  size={17}
                  className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
                />
                <input
                  id="forgot-email"
                  name="email"
                  type="email"
                  autoComplete="email"
                  required
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  className="mr-input w-full rounded-xl py-3 pl-10 pr-4 text-sm"
                  placeholder="name@mediraksha.local"
                />
              </div>
            </div>

            <button
              type="submit"
              disabled={loading}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-blue-700 py-3 text-sm font-semibold text-white shadow-sm transition hover:from-blue-500 hover:to-blue-600 active:scale-[0.99] disabled:opacity-65"
            >
              {loading ? (
                <>
                  <RefreshCw size={16} className="animate-spin" />
                  <span>Sending Request...</span>
                </>
              ) : (
                <>
                  <span>Send Reset Link</span>
                  <ArrowRight size={16} />
                </>
              )}
            </button>

            <div className="pt-1 text-center">
              <Link
                to="/login"
                className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 transition hover:text-blue-700 dark:text-cyan-300 dark:hover:text-cyan-200"
              >
                <ArrowLeft size={14} />
                <span>Back to Sign In</span>
              </Link>
            </div>
          </form>
        )}
      </div>
    </AuthSplitLayout>
  );
}
