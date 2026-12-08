import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import {
  Mail,
  Lock,
  Eye,
  EyeOff,
  ArrowRight,
  AlertTriangle,
  RefreshCw,
  ShieldCheck,
  Activity,
  Building2,
  ShoppingCart,
  Compass,
} from "lucide-react";
import { useAuth } from "../context/AuthContext";
import AuthSplitLayout from "../components/login/AuthSplitLayout";
import { DEMO_ROLE_PROFILES, ROLES } from "../utils/roles";
import { extractAuthError } from "../utils/authValidation";

const DEMO_ROLE_ICONS = {
  [ROLES.DISTRICT_ADMIN]: ShieldCheck,
  [ROLES.DISTRICT_PHARMACIST]: Activity,
  [ROLES.FACILITY_PHARMACIST]: Building2,
  [ROLES.PROCUREMENT_OFFICER]: ShoppingCart,
};

export default function Login() {
  const { user, login, demoLogin, loading } = useAuth();
  const navigate = useNavigate();

  const [form, setForm] = useState({
    email: "",
    password: "",
  });

  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [demoError, setDemoError] = useState("");
  const [activeDemoRole, setActiveDemoRole] = useState(null);

  if (user) {
    return <Navigate to="/dashboard" replace />;
  }

  const handleChange = (e) => {
    setForm((prev) => ({
      ...prev,
      [e.target.name]: e.target.value,
    }));
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setDemoError("");

    try {
      await login(form);
      navigate("/dashboard");
    } catch (err) {
      setError(
        extractAuthError(err, "Login failed. Please try again.")
      );
    }
  };

  const handleDemoLogin = async (role) => {
    if (loading || activeDemoRole) return;
    setError("");
    setDemoError("");
    setActiveDemoRole(role);

    try {
      await demoLogin(role);
      navigate("/dashboard");
    } catch (err) {
      setDemoError(
        extractAuthError(
          err,
          "Unable to start demo session. Please try again in a moment."
        )
      );
    } finally {
      setActiveDemoRole(null);
    }
  };

  const isBusy = loading || Boolean(activeDemoRole);

  return (
    <AuthSplitLayout maxWidthClass="max-w-xl">
      <div className="space-y-5">
        <div className="mr-card relative overflow-hidden rounded-2xl p-6 shadow-xl sm:p-8">
          <div className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-blue-600 via-cyan-500 to-blue-600" />

          <div className="mb-6">
            <h2 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              Sign in to your workspace
            </h2>
            <p className="mt-1.5 text-sm text-slate-500 dark:text-slate-400">
              Enter your authorized healthcare staff credentials to continue.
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

          <form onSubmit={handleSubmit} className="space-y-5">
            <div>
              <label
                htmlFor="email"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Email Address
              </label>
              <div className="relative">
                <Mail
                  size={17}
                  className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
                />
                <input
                  id="email"
                  name="email"
                  type="email"
                  autoComplete="username"
                  required
                  value={form.email}
                  onChange={handleChange}
                  className="mr-input w-full rounded-xl py-3 pl-10 pr-4 text-sm"
                  placeholder="name@mediraksha.local"
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="password"
                className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Password
              </label>
              <div className="relative">
                <Lock
                  size={17}
                  className="pointer-events-none absolute left-3.5 top-1/2 -translate-y-1/2 text-slate-400"
                />
                <input
                  id="password"
                  name="password"
                  type={showPassword ? "text" : "password"}
                  autoComplete="current-password"
                  required
                  value={form.password}
                  onChange={handleChange}
                  className="mr-input w-full rounded-xl py-3 pl-10 pr-11 text-sm"
                  placeholder="Enter your password"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword((prev) => !prev)}
                  aria-label={showPassword ? "Hide password" : "Show password"}
                  aria-pressed={showPassword}
                  className="absolute right-3 top-1/2 -translate-y-1/2 rounded-lg p-1.5 text-slate-400 transition hover:bg-slate-200/60 hover:text-slate-700 dark:hover:bg-white/10 dark:hover:text-white"
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>

              <div className="mt-2 flex justify-end">
                <Link
                  to="/forgot-password"
                  className="text-xs font-semibold text-blue-600 transition hover:text-blue-700 dark:text-cyan-300 dark:hover:text-cyan-200"
                >
                  Forgot password?
                </Link>
              </div>
            </div>

            <button
              type="submit"
              disabled={isBusy}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-gradient-to-r from-blue-600 to-blue-700 py-3 text-sm font-semibold text-white shadow-sm transition hover:from-blue-500 hover:to-blue-600 active:scale-[0.99] disabled:opacity-65"
            >
              {loading && !activeDemoRole ? (
                <>
                  <RefreshCw size={16} className="animate-spin" />
                  <span>Signing in...</span>
                </>
              ) : (
                <>
                  <span>Sign In</span>
                  <ArrowRight size={16} />
                </>
              )}
            </button>
          </form>
        </div>

        {/* Recruiter Demo Access Section */}
        <section
          aria-labelledby="recruiter-demo-heading"
          className="mr-card relative overflow-hidden rounded-2xl p-5 shadow-lg sm:p-6"
        >
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <div className="inline-flex items-center gap-1.5 rounded-full border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-[11px] font-semibold text-blue-700 dark:border-cyan-400/30 dark:bg-blue-500/15 dark:text-cyan-200">
                <Compass size={12} />
                <span>Instant Role Evaluation</span>
              </div>
              <h3
                id="recruiter-demo-heading"
                className="mt-2 text-base font-bold tracking-tight text-slate-900 dark:text-white sm:text-lg"
              >
                Explore MediRaksha AI – Recruiter Demo Access
              </h3>
              <p className="mt-1 text-xs leading-relaxed text-slate-500 dark:text-slate-400">
                Select a role below to explore live RBAC dashboards with
                simulated healthcare data in read-only demo mode—no credentials
                required.
              </p>
            </div>
          </div>

          {demoError && (
            <div
              role="alert"
              className="mt-4 flex items-start gap-2.5 rounded-xl border border-red-200 bg-red-50 p-3 text-xs text-red-700 dark:border-red-500/30 dark:bg-red-500/15 dark:text-red-300"
            >
              <AlertTriangle size={15} className="mt-0.5 shrink-0" />
              <span>{demoError}</span>
            </div>
          )}

          <div className="mt-4 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {DEMO_ROLE_PROFILES.map((profile) => {
              const Icon = DEMO_ROLE_ICONS[profile.role] || ShieldCheck;
              const isLaunching = activeDemoRole === profile.role;

              return (
                <div
                  key={profile.role}
                  className="mr-card-subtle flex flex-col justify-between rounded-xl p-3.5 transition hover:border-blue-400/50 hover:shadow-xs"
                >
                  <div>
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-2">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-blue-600/10 text-blue-600 ring-1 ring-blue-500/20 dark:bg-blue-500/15 dark:text-cyan-300 dark:ring-blue-400/30">
                          <Icon size={16} />
                        </div>
                        <div className="min-w-0">
                          <p className="text-sm font-bold text-slate-900 dark:text-white">
                            {profile.title}
                          </p>
                          <p className="text-[10px] font-semibold uppercase tracking-wider text-blue-600 dark:text-cyan-300">
                            {profile.scope}
                          </p>
                        </div>
                      </div>
                    </div>

                    <p className="mt-2.5 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
                      {profile.description}
                    </p>
                  </div>

                  <button
                    type="button"
                    disabled={isBusy}
                    onClick={() => handleDemoLogin(profile.role)}
                    aria-label={`Explore Demo as ${profile.title}`}
                    className="mr-btn-secondary mt-3.5 inline-flex w-full items-center justify-center gap-1.5 rounded-lg px-3 py-2 text-xs font-semibold hover:!border-blue-500 hover:!bg-blue-600 hover:!text-white disabled:opacity-60 dark:hover:!bg-blue-600 dark:hover:!text-white"
                  >
                    {isLaunching ? (
                      <>
                        <RefreshCw size={13} className="animate-spin" />
                        <span>Launching Demo...</span>
                      </>
                    ) : (
                      <>
                        <span>Explore Demo</span>
                        <ArrowRight size={13} />
                      </>
                    )}
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      </div>
    </AuthSplitLayout>
  );
}
