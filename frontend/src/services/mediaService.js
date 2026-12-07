import api from "./api";

const CLIENT_CACHE_TTL_MS = 30 * 60 * 1000;

export const MEDIA_CATEGORIES = [
  {
    key: "hospital",
    label: "Hospital",
    shortLabel: "Hospital",
    description: "District and referral hospital care centers",
  },
  {
    key: "healthcare_facility",
    label: "Healthcare facility",
    shortLabel: "Clinics & PHCs",
    description: "Community and primary healthcare facilities",
  },
  {
    key: "pharmacy",
    label: "Pharmacy",
    shortLabel: "Pharmacy",
    description: "Medicine dispensing and pharmacy operations",
  },
  {
    key: "pharmaceutical_warehouse",
    label: "Pharmaceutical warehouse",
    shortLabel: "Warehouse",
    description: "Regional cold-chain and bulk medicine depots",
  },
  {
    key: "healthcare_professionals",
    label: "Healthcare professionals",
    shortLabel: "Care Teams",
    description: "Pharmacists, clinicians, and supply coordinators",
  },
];

const CATEGORY_LOOKUP = new Map(
  MEDIA_CATEGORIES.flatMap((item) => [
    [item.key, item],
    [item.label.toLowerCase(), item],
  ])
);

const mediaCache = new Map();
const inFlightRequests = new Map();

export function normalizeMediaCategory(category) {
  const cleaned = String(category || "hospital")
    .trim()
    .toLowerCase()
    .replace(/[\s-]+/g, "_");
  return (
    CATEGORY_LOOKUP.get(cleaned) ||
    CATEGORY_LOOKUP.get(String(category || "").trim().toLowerCase()) ||
    MEDIA_CATEGORIES[0]
  );
}

/**
 * Map a real facility record from /api/facilities to a supported Unsplash imagery category.
 */
export function mapFacilityToMediaCategory(facility) {
  if (!facility) return "Healthcare facility";
  if (facility.is_warehouse) return "Pharmaceutical warehouse";

  const combined = `${facility.type || ""} ${facility.name || ""}`.toLowerCase();
  if (combined.includes("warehouse") || combined.includes("depot")) {
    return "Pharmaceutical warehouse";
  }
  if (combined.includes("pharmacy") || combined.includes("dispensary")) {
    return "Pharmacy";
  }
  if (combined.includes("hospital")) {
    return "Hospital";
  }
  return "Healthcare facility";
}

function makeCacheKey(categoryKey, perPage, orientation) {
  return `${categoryKey}::${perPage}::${orientation}`;
}

export function clearFrontendMediaCache() {
  mediaCache.clear();
  inFlightRequests.clear();
}

/**
 * Fetch curated healthcare images from the MediRaksha backend Unsplash proxy.
 * Uses the authenticated Axios instance (JWT header preserved) and frontend caching.
 */
export async function fetchHealthcareImages({
  category = "Hospital",
  perPage = 4,
  orientation = "landscape",
  forceRefresh = false,
} = {}) {
  const meta = normalizeMediaCategory(category);
  const safePerPage = Math.max(1, Math.min(20, Number(perPage) || 4));
  const safeOrientation = ["landscape", "portrait", "squarish"].includes(
    orientation
  )
    ? orientation
    : "landscape";

  const cacheKey = makeCacheKey(meta.key, safePerPage, safeOrientation);
  const now = Date.now();

  if (!forceRefresh) {
    const cached = mediaCache.get(cacheKey);
    if (cached && now - cached.storedAt < CLIENT_CACHE_TTL_MS) {
      return {
        ...cached.data,
        clientCached: true,
      };
    }
  }

  if (!forceRefresh && inFlightRequests.has(cacheKey)) {
    return inFlightRequests.get(cacheKey);
  }

  const requestPromise = api
    .get("/api/media/healthcare-images", {
      params: {
        category: meta.label,
        per_page: safePerPage,
        orientation: safeOrientation,
      },
    })
    .then((response) => {
      const payload = response.data || {};
      const normalized = {
        success: Boolean(payload.success),
        category: payload.category || meta.key,
        categoryLabel: payload.category_label || meta.label,
        images: Array.isArray(payload.images) ? payload.images : [],
        backendCached: Boolean(payload.cached),
        unavailable: !Array.isArray(payload.images) || payload.images.length === 0,
        error: "",
      };

      if (!normalized.unavailable) {
        mediaCache.set(cacheKey, {
          storedAt: Date.now(),
          data: normalized,
        });
      }

      return normalized;
    })
    .catch((err) => {
      const status = err?.response?.status;
      const detail = err?.response?.data?.detail;
      const message =
        (typeof detail === "object" ? detail?.message : detail) ||
        (status === 429
          ? "Image service rate limit reached."
          : "Curated photography temporarily unavailable.");

      return {
        success: false,
        category: meta.key,
        categoryLabel: meta.label,
        images: [],
        backendCached: false,
        unavailable: true,
        error: message,
      };
    })
    .finally(() => {
      inFlightRequests.delete(cacheKey);
    });

  inFlightRequests.set(cacheKey, requestPromise);
  return requestPromise;
}
