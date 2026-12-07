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

export function hasRole(user, allowedRoles) {
  if (!allowedRoles || allowedRoles.length === 0) return true;
  if (!user?.role) return false;
  return allowedRoles.includes(user.role);
}

export function canApproveTransfers(user) {
  return hasRole(user, DISTRICT_APPROVAL_ROLES);
}

export function canGenerateNotifications(user) {
  return hasRole(user, DISTRICT_APPROVAL_ROLES);
}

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
