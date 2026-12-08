/**
 * Role-based access capabilities and route metadata aligned with FastAPI RBAC.
 */

export const ROLES = {
  DISTRICT_ADMIN: "DISTRICT_ADMIN",
  DISTRICT_PHARMACIST: "DISTRICT_PHARMACIST",
  FACILITY_PHARMACIST: "FACILITY_PHARMACIST",
  PROCUREMENT_OFFICER: "PROCUREMENT_OFFICER",
};

export const ALL_ROLES = [
  ROLES.DISTRICT_ADMIN,
  ROLES.DISTRICT_PHARMACIST,
  ROLES.FACILITY_PHARMACIST,
  ROLES.PROCUREMENT_OFFICER,
];

export const CLINICAL_SUPPLY_ROLES = [
  ROLES.DISTRICT_ADMIN,
  ROLES.DISTRICT_PHARMACIST,
  ROLES.FACILITY_PHARMACIST,
];

export const DISTRICT_APPROVAL_ROLES = [
  ROLES.DISTRICT_ADMIN,
  ROLES.DISTRICT_PHARMACIST,
];

export function isDemoUser(user) {
  return Boolean(user?.is_demo);
}

export function hasRole(user, allowedRoles) {
  if (!allowedRoles || allowedRoles.length === 0) return true;
  if (!user?.role) return false;
  return allowedRoles.includes(user.role);
}

export function canApproveTransfers(user) {
  if (isDemoUser(user)) return false;
  return hasRole(user, DISTRICT_APPROVAL_ROLES);
}

export function canGenerateNotifications(user) {
  if (isDemoUser(user)) return false;
  return hasRole(user, DISTRICT_APPROVAL_ROLES);
}

export function canManageNotifications(user) {
  return Boolean(user) && !isDemoUser(user);
}

export const DEMO_ROLE_PROFILES = [
  {
    role: ROLES.DISTRICT_ADMIN,
    title: "District Admin",
    scope: "District-Wide Oversight",
    description:
      "Full visibility across all facilities, stockout alerts, expiry intelligence, redistribution queues, procurement, and analytics.",
  },
  {
    role: ROLES.DISTRICT_PHARMACIST,
    title: "District Pharmacist",
    scope: "Clinical & Transfer Review",
    description:
      "District-wide stockout and expiry monitoring, inter-facility transfer inspection, demand forecasts, and AI copilot access.",
  },
  {
    role: ROLES.FACILITY_PHARMACIST,
    title: "Facility Pharmacist",
    scope: "Facility FAC003 · Patamata UHC",
    description:
      "Facility-scoped operations for Urban Health Centre Patamata: local stockouts, batch expiry, transfers, and inventory.",
  },
  {
    role: ROLES.PROCUREMENT_OFFICER,
    title: "Procurement Officer",
    scope: "Replenishment & Orders",
    description:
      "Focused procurement workspace with reorder recommendations, demand forecasts, inventory ledger, and procurement alerts.",
  },
];

export const ROUTE_META = {
  "/dashboard": {
    title: "Executive Overview",
    subtitle: "District-wide supply chain health & operational metrics",
    section: "Intelligence",
    allowedRoles: ALL_ROLES,
  },
  "/stockouts": {
    title: "Stockout Intelligence",
    subtitle: "Predictive stock depletion & critical shortage monitoring",
    section: "Intelligence",
    allowedRoles: CLINICAL_SUPPLY_ROLES,
  },
  "/expiry": {
    title: "Expiry Management",
    subtitle: "Batch shelf-life risk & predicted wastage prevention",
    section: "Intelligence",
    allowedRoles: CLINICAL_SUPPLY_ROLES,
  },
  "/redistribution": {
    title: "Redistribution",
    subtitle: "Inter-facility surplus balancing & transfer routing",
    section: "Operations",
    allowedRoles: CLINICAL_SUPPLY_ROLES,
  },
  "/approvals": {
    title: "Transfer Approvals",
    subtitle: "Review and authorize pending medicine transfers",
    section: "Operations",
    allowedRoles: CLINICAL_SUPPLY_ROLES,
  },
  "/procurement": {
    title: "Procurement",
    subtitle: "Reorder point replenishment & supplier order planning",
    section: "Operations",
    allowedRoles: ALL_ROLES,
  },
  "/forecasting": {
    title: "Demand Forecasting",
    subtitle: "Multi-model consumption projections & accuracy benchmarks",
    section: "Intelligence",
    allowedRoles: ALL_ROLES,
  },
  "/inventory": {
    title: "Inventory",
    subtitle: "Batch-level stock ledger across healthcare facilities",
    section: "Operations",
    allowedRoles: ALL_ROLES,
  },
  "/chatbot": {
    title: "AI Assistant",
    subtitle: "Conversational supply-chain copilot grounded in live data",
    section: "Tools",
    allowedRoles: ALL_ROLES,
  },
  "/notifications": {
    title: "Notifications",
    subtitle: "Real-time critical alerts & operational event feed",
    section: "Tools",
    allowedRoles: ALL_ROLES,
  },
};
