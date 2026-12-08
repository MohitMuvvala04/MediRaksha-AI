import assert from "node:assert/strict";
import fs from "node:fs";
import { registerHooks } from "node:module";
import test from "node:test";
import { fileURLToPath } from "node:url";

import {
  PASSWORD_RULES,
  extractAuthError,
  isValidEmail,
  validatePasswordStrength,
} from "../src/utils/authValidation.js";
import {
  exportToCsv,
  extractRecords,
  formatDate,
  formatNumber,
  formatRoleLabel,
  getField,
} from "../src/utils/formatters.js";
import {
  ALL_ROLES,
  CLINICAL_SUPPLY_ROLES,
  DEMO_ROLE_PROFILES,
  DISTRICT_APPROVAL_ROLES,
  ROLES,
  ROUTE_META,
  canApproveTransfers,
  canGenerateNotifications,
  canManageNotifications,
  hasRole,
  isDemoUser,
} from "../src/utils/roles.js";

// Shim extensionless relative imports and Vite `import.meta.env` under Node ESM
registerHooks({
  resolve(specifier, context, nextResolve) {
    if (
      (specifier.startsWith("./") || specifier.startsWith("../")) &&
      !specifier.endsWith(".js") &&
      !specifier.endsWith(".mjs")
    ) {
      try {
        return nextResolve(specifier, context);
      } catch {
        return nextResolve(`${specifier}.js`, context);
      }
    }
    return nextResolve(specifier, context);
  },
  load(url, context, nextLoad) {
    if (url.endsWith("/src/services/api.js")) {
      const source = fs
        .readFileSync(fileURLToPath(url), "utf8")
        .replaceAll("import.meta.env.VITE_API_URL", "globalThis.__TEST_VITE_API_URL");
      return { format: "module", source, shortCircuit: true };
    }
    return nextLoad(url, context);
  },
});

globalThis.__TEST_VITE_API_URL = "https://api.mediraksha.test";
const storageMap = new Map();
globalThis.localStorage = {
  getItem: (key) => (storageMap.has(key) ? storageMap.get(key) : null),
  setItem: (key, value) => storageMap.set(key, String(value)),
  removeItem: (key) => storageMap.delete(key),
  clear: () => storageMap.clear(),
};

const apiModule = await import("../src/services/api.js");
const api = apiModule.default;
const { setUnauthorizedHandler } = apiModule;
const {
  clearFrontendMediaCache,
  fetchHealthcareImages,
  mapFacilityToMediaCategory,
  normalizeMediaCategory,
} = await import("../src/services/mediaService.js");

test("authValidation: email and password strength rules", () => {
  assert.equal(isValidEmail("pharmacist@mediraksha.local"), true);
  assert.equal(isValidEmail("  ADMIN@example.org "), true);
  assert.equal(isValidEmail("not-an-email"), false);
  assert.equal(isValidEmail("user@domain"), false);

  assert.equal(PASSWORD_RULES.length, 5);
  assert.match(validatePasswordStrength("Short#1"), /12 to 128 characters/);
  assert.match(validatePasswordStrength("alllowercase12#"), /uppercase/);
  assert.match(validatePasswordStrength("ALLUPPERCASE12#"), /lowercase/);
  assert.match(validatePasswordStrength("NoDigitsHere##"), /number/);
  assert.match(validatePasswordStrength("NoSpecialChar123"), /special character/);
  assert.equal(validatePasswordStrength("ValidPass#1234"), "");
});

test("authValidation: extractAuthError handles FastAPI strings, Pydantic arrays, and fallback", () => {
  assert.equal(
    extractAuthError({ response: { data: { detail: "Invalid credentials." } } }, "Fallback"),
    "Invalid credentials."
  );
  assert.equal(
    extractAuthError(
      { response: { data: { detail: [{ msg: "Value error, Password must contain digit" }] } } },
      "Fallback"
    ),
    "Password must contain digit"
  );
  assert.equal(extractAuthError({ message: "Network Error" }, "Fallback"), "Network Error");
  assert.equal(extractAuthError({}, "Fallback"), "Fallback");
});

test("roles: RBAC helpers and route metadata match backend roles", () => {
  assert.equal(ALL_ROLES.length, 4);
  assert.equal(CLINICAL_SUPPLY_ROLES.includes(ROLES.PROCUREMENT_OFFICER), false);
  assert.equal(DISTRICT_APPROVAL_ROLES.includes(ROLES.FACILITY_PHARMACIST), false);

  assert.equal(hasRole({ role: ROLES.DISTRICT_ADMIN }, DISTRICT_APPROVAL_ROLES), true);
  assert.equal(hasRole({ role: ROLES.FACILITY_PHARMACIST }, DISTRICT_APPROVAL_ROLES), false);
  assert.equal(hasRole(null, ALL_ROLES), false);
  assert.equal(hasRole(null, []), true);

  assert.equal(canApproveTransfers({ role: ROLES.DISTRICT_PHARMACIST }), true);
  assert.equal(canApproveTransfers({ role: ROLES.PROCUREMENT_OFFICER }), false);
  assert.equal(canGenerateNotifications({ role: ROLES.DISTRICT_ADMIN }), true);
  assert.equal(canGenerateNotifications({ role: ROLES.FACILITY_PHARMACIST }), false);

  assert.deepEqual(ROUTE_META["/stockouts"].allowedRoles, CLINICAL_SUPPLY_ROLES);
  assert.deepEqual(ROUTE_META["/procurement"].allowedRoles, ALL_ROLES);
});

test("roles: recruiter demo mode profiles and read-only capability guards", () => {
  assert.equal(DEMO_ROLE_PROFILES.length, 4);
  assert.deepEqual(
    DEMO_ROLE_PROFILES.map((profile) => profile.role),
    [
      ROLES.DISTRICT_ADMIN,
      ROLES.DISTRICT_PHARMACIST,
      ROLES.FACILITY_PHARMACIST,
      ROLES.PROCUREMENT_OFFICER,
    ]
  );

  for (const profile of DEMO_ROLE_PROFILES) {
    assert.ok(profile.title.length > 0);
    assert.ok(profile.description.length > 10);
    assert.equal("password" in profile, false);
    assert.equal("email" in profile, false);
  }

  const demoAdmin = { role: ROLES.DISTRICT_ADMIN, is_demo: true };
  const normalAdmin = { role: ROLES.DISTRICT_ADMIN, is_demo: false };

  assert.equal(isDemoUser(demoAdmin), true);
  assert.equal(isDemoUser(normalAdmin), false);
  assert.equal(isDemoUser(null), false);

  // Demo users are strictly read-only for mutating workflows while preserving normal users
  assert.equal(canApproveTransfers(demoAdmin), false);
  assert.equal(canGenerateNotifications(demoAdmin), false);
  assert.equal(canManageNotifications(demoAdmin), false);

  assert.equal(canApproveTransfers(normalAdmin), true);
  assert.equal(canGenerateNotifications(normalAdmin), true);
  assert.equal(canManageNotifications(normalAdmin), true);
});

test("formatters: numeric/date formatting, record extraction, and CSV formula sanitization", () => {
  assert.equal(formatNumber(null), "0");
  assert.equal(formatNumber(Number.NaN), "0");
  assert.equal(formatRoleLabel("FACILITY_PHARMACIST"), "Facility Pharmacist");
  assert.equal(formatDate(null), "—");
  assert.notEqual(formatDate("2026-05-10"), "—");

  assert.equal(getField({ a: null, b: "ok" }, ["a", "b"], "def"), "ok");
  assert.equal(getField({}, ["missing"], "fallback"), "fallback");

  assert.deepEqual(extractRecords([{ id: 1 }]), [{ id: 1 }]);
  assert.deepEqual(extractRecords({ data: [{ id: 2 }] }), [{ id: 2 }]);
  assert.deepEqual(extractRecords({ custom: [{ id: 3 }] }, ["custom"]), [{ id: 3 }]);
  assert.deepEqual(extractRecords({ unexpected: "nope" }), []);

  // Capture Blob content generated by exportToCsv
  let capturedCsv = "";
  const origBlob = globalThis.Blob;
  const origUrl = globalThis.URL;
  const origDoc = globalThis.document;

  globalThis.Blob = class MockBlob {
    constructor(parts) {
      capturedCsv = parts.join("");
    }
  };
  globalThis.URL = {
    createObjectURL: () => "blob:mock",
    revokeObjectURL: () => {},
  };
  const mockLink = {
    href: "",
    setAttribute: () => {},
    click: () => {},
  };
  globalThis.document = {
    createElement: () => mockLink,
    body: {
      appendChild: () => {},
      removeChild: () => {},
    },
  };

  try {
    exportToCsv(
      "report.csv",
      [
        { key: "name", label: "Name" },
        { key: "delta", label: "Delta" },
      ],
      [
        { name: "=CMD|' /C calc'!A0", delta: -15.5 },
        { name: "+SUM(A1:A2)", delta: "-1+1" },
        { name: "@RISK", delta: 42 },
      ]
    );
  } finally {
    globalThis.Blob = origBlob;
    globalThis.URL = origUrl;
    globalThis.document = origDoc;
  }

  const lines = capturedCsv.split("\n");
  assert.equal(lines[0], "Name,Delta");
  assert.ok(lines[1].startsWith("'=CMD"));
  assert.ok(lines[1].endsWith(",-15.5")); // Plain negative number preserved
  assert.ok(lines[2].startsWith("'+SUM(A1:A2),'")); // Non-numeric leading '-' escaped
  assert.ok(lines[3].startsWith("'@RISK,42"));
});

test("api interceptors: attaches Bearer token and fires 401 unauthorized handler outside login", async () => {
  localStorage.clear();
  localStorage.setItem("access_token", "jwt-token-xyz");

  let authHeader = "";
  let unauthorizedCalls = 0;
  setUnauthorizedHandler(() => {
    unauthorizedCalls += 1;
  });

  api.defaults.adapter = async (config) => {
    authHeader = config.headers.Authorization || "";
    if (config.url === "/api/protected") {
      return Promise.reject({
        config,
        response: { status: 401, data: { detail: "Expired token" } },
      });
    }
    if (config.url === "/api/auth/login") {
      return Promise.reject({
        config,
        response: { status: 401, data: { detail: "Bad credentials" } },
      });
    }
    return {
      status: 200,
      statusText: "OK",
      headers: {},
      config,
      data: { ok: true },
    };
  };

  const okRes = await api.get("/api/dashboard/summary");
  assert.equal(okRes.data.ok, true);
  assert.equal(authHeader, "Bearer jwt-token-xyz");

  await assert.rejects(() => api.post("/api/auth/login", {}));
  assert.equal(unauthorizedCalls, 0);

  await assert.rejects(() => api.get("/api/protected"));
  assert.equal(unauthorizedCalls, 1);
  setUnauthorizedHandler(null);
});

test("mediaService: maps facilities, caches successful responses, and handles 429 fallback", async () => {
  clearFrontendMediaCache();
  assert.equal(normalizeMediaCategory("pharmaceutical warehouse").key, "pharmaceutical_warehouse");
  assert.equal(normalizeMediaCategory("unknown_type").key, "hospital");
  assert.equal(mapFacilityToMediaCategory({ is_warehouse: true }), "Pharmaceutical warehouse");
  assert.equal(mapFacilityToMediaCategory({ name: "Guntur Pharmacy" }), "Pharmacy");
  assert.equal(mapFacilityToMediaCategory({ type: "District Hospital" }), "Hospital");

  let callCount = 0;
  api.defaults.adapter = async (config) => {
    callCount += 1;
    if (config.params?.category === "Pharmacy") {
      return Promise.reject({
        config,
        response: { status: 429, data: {} },
      });
    }
    return {
      status: 200,
      statusText: "OK",
      headers: {},
      config,
      data: {
        success: true,
        category: "hospital",
        category_label: "Hospital",
        cached: false,
        images: [{ id: "img-1", url: "https://images.example.com/1.jpg" }],
      },
    };
  };

  const first = await fetchHealthcareImages({ category: "Hospital", perPage: 4 });
  assert.equal(first.success, true);
  assert.equal(first.images.length, 1);
  assert.equal(callCount, 1);

  // Second call returns cached client response without calling backend again
  const second = await fetchHealthcareImages({ category: "Hospital", perPage: 4 });
  assert.equal(second.clientCached, true);
  assert.equal(callCount, 1);

  // 429 graceful error normalization
  const rateLimited = await fetchHealthcareImages({ category: "Pharmacy", perPage: 2 });
  assert.equal(rateLimited.success, false);
  assert.equal(rateLimited.unavailable, true);
  assert.equal(rateLimited.error, "Image service rate limit reached.");
});
