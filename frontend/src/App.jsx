import { lazy, Suspense } from "react";
import {
  BrowserRouter,
  Routes,
  Route,
  Navigate,
} from "react-router-dom";
import { ShieldCheck } from "lucide-react";

import ProtectedRoute from "./components/ProtectedRoute";
import DashboardLayout from "./components/layout/DashboardLayout";
import { CLINICAL_SUPPLY_ROLES } from "./utils/roles";

const Login = lazy(() => import("./pages/Login"));
const ForgotPassword = lazy(() => import("./pages/ForgotPassword"));
const ResetPassword = lazy(() => import("./pages/ResetPassword"));
const Dashboard = lazy(() => import("./pages/Dashboard"));
const Stockouts = lazy(() => import("./pages/Stockouts"));
const Expiry = lazy(() => import("./pages/Expiry"));
const Redistribution = lazy(() => import("./pages/Redistribution"));
const Approvals = lazy(() => import("./pages/Approvals"));
const Procurement = lazy(() => import("./pages/Procurement"));
const Forecasting = lazy(() => import("./pages/Forecasting"));
const Inventory = lazy(() => import("./pages/Inventory"));
const Chatbot = lazy(() => import("./pages/Chatbot"));
const Notifications = lazy(() => import("./pages/Notifications"));

function AppFallback() {
  return (
    <div
      className="flex min-h-screen flex-col items-center justify-center px-4 transition-colors"
      style={{ backgroundColor: "var(--mr-bg)", color: "var(--mr-text)" }}
    >
      <div className="flex h-12 w-12 items-center justify-center rounded-2xl bg-blue-600/10 ring-1 ring-blue-500/30 dark:bg-blue-500/15">
        <ShieldCheck
          size={24}
          className="animate-pulse text-blue-600 dark:text-blue-400"
        />
      </div>
      <p className="mt-3 text-xs font-medium text-slate-600 dark:text-slate-300">
        Loading MediRaksha AI...
      </p>
    </div>
  );
}

function App() {
  return (
    <BrowserRouter>
      <Suspense fallback={<AppFallback />}>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />

          <Route
            element={
              <ProtectedRoute>
                <DashboardLayout />
              </ProtectedRoute>
            }
          >
            <Route path="/dashboard" element={<Dashboard />} />
            <Route
              path="/stockouts"
              element={
                <ProtectedRoute allowedRoles={CLINICAL_SUPPLY_ROLES}>
                  <Stockouts />
                </ProtectedRoute>
              }
            />
            <Route
              path="/expiry"
              element={
                <ProtectedRoute allowedRoles={CLINICAL_SUPPLY_ROLES}>
                  <Expiry />
                </ProtectedRoute>
              }
            />
            <Route
              path="/redistribution"
              element={
                <ProtectedRoute allowedRoles={CLINICAL_SUPPLY_ROLES}>
                  <Redistribution />
                </ProtectedRoute>
              }
            />
            <Route
              path="/approvals"
              element={
                <ProtectedRoute allowedRoles={CLINICAL_SUPPLY_ROLES}>
                  <Approvals />
                </ProtectedRoute>
              }
            />
            <Route path="/procurement" element={<Procurement />} />
            <Route path="/forecasting" element={<Forecasting />} />
            <Route path="/inventory" element={<Inventory />} />
            <Route path="/chatbot" element={<Chatbot />} />
            <Route path="/notifications" element={<Notifications />} />
          </Route>

          <Route path="/" element={<Navigate to="/dashboard" replace />} />
          <Route path="*" element={<Navigate to="/dashboard" replace />} />
        </Routes>
      </Suspense>
    </BrowserRouter>
  );
}

export default App;
