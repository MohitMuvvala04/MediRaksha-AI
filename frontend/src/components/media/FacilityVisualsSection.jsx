import { useEffect, useMemo, useState } from "react";
import { Building2, MapPin, Warehouse } from "lucide-react";

import api from "../../services/api";
import {
  fetchHealthcareImages,
  mapFacilityToMediaCategory,
  MEDIA_CATEGORIES,
} from "../../services/mediaService";
import HealthcareImage from "./HealthcareImage";

/**
 * Compact healthcare supply-chain visual showcase combining curated Unsplash
 * category imagery with real facilities returned by GET /api/facilities.
 */
export default function FacilityVisualsSection() {
  const [activeTab, setActiveTab] = useState("ALL");
  const [facilities, setFacilities] = useState([]);
  const [facilitiesLoading, setFacilitiesLoading] = useState(true);
  const [categoryImages, setCategoryImages] = useState({});
  const [loadedKeys, setLoadedKeys] = useState({});

  useEffect(() => {
    let active = true;

    api
      .get("/api/facilities")
      .then((res) => {
        if (!active) return;
        const rows = Array.isArray(res.data?.facilities)
          ? res.data.facilities
          : [];
        setFacilities(rows);
      })
      .catch(() => {
        if (!active) return;
        setFacilities([]);
      })
      .finally(() => {
        if (active) setFacilitiesLoading(false);
      });

    return () => {
      active = false;
    };
  }, []);

  const facilityCards = useMemo(() => {
    const categoryOffsets = {};

    return facilities.map((facility) => {
      const categoryLabel = mapFacilityToMediaCategory(facility);
      const categoryKey = categoryLabel
        .toLowerCase()
        .replace(/[\s-]+/g, "_");
      const offset = categoryOffsets[categoryKey] || 0;
      categoryOffsets[categoryKey] = offset + 1;

      const pool = categoryImages[categoryKey] || [];
      const pickedImage =
        pool.length > 0 ? pool[offset % pool.length] : null;

      return {
        facility,
        categoryKey,
        categoryLabel,
        image: pickedImage,
      };
    });
  }, [facilities, categoryImages]);

  const filteredFacilityCards = useMemo(() => {
    if (activeTab === "ALL") return facilityCards.slice(0, 4);
    return facilityCards.filter((item) => item.categoryKey === activeTab);
  }, [activeTab, facilityCards]);

  // Fetch only the categories currently displayed (reuses client cache automatically)
  const requiredCategoryKeys = useMemo(() => {
    if (activeTab !== "ALL") return [activeTab];
    if (filteredFacilityCards.length > 0) {
      return [...new Set(filteredFacilityCards.map((c) => c.categoryKey))];
    }
    if (!facilitiesLoading) {
      return MEDIA_CATEGORIES.slice(0, 4).map((c) => c.key);
    }
    return [];
  }, [activeTab, filteredFacilityCards, facilitiesLoading]);

  useEffect(() => {
    let active = true;
    const missing = requiredCategoryKeys.filter((key) => !loadedKeys[key]);
    if (missing.length === 0) return undefined;

    Promise.all(
      missing.map((key) => {
        const meta = MEDIA_CATEGORIES.find((c) => c.key === key);
        return fetchHealthcareImages({
          category: meta?.label || "Hospital",
          perPage: 4,
        }).then((res) => [key, res.images || []]);
      })
    ).then((entries) => {
      if (!active) return;
      setCategoryImages((prev) => ({
        ...prev,
        ...Object.fromEntries(entries),
      }));
      setLoadedKeys((prev) => ({
        ...prev,
        ...Object.fromEntries(entries.map(([key]) => [key, true])),
      }));
    });

    return () => {
      active = false;
    };
  }, [requiredCategoryKeys, loadedKeys]);

  const activeCategoryMeta = MEDIA_CATEGORIES.find((c) => c.key === activeTab);
  const fallbackCategoryPool =
    activeTab !== "ALL" ? categoryImages[activeTab] || [] : [];

  return (
    <section
      aria-labelledby="healthcare-visuals-heading"
      className="mr-card rounded-2xl p-5 sm:p-6"
    >
      <div className="mb-4 flex flex-col gap-3 border-b border-[var(--mr-border)] pb-4 lg:flex-row lg:items-center lg:justify-between">
        <div className="flex items-start gap-3">
          <div className="mr-card flex h-9 w-9 shrink-0 items-center justify-center rounded-xl text-blue-600 dark:text-cyan-300">
            <Building2 size={18} />
          </div>
          <div>
            <h2
              id="healthcare-visuals-heading"
              className="text-base font-bold text-slate-900 dark:text-white"
            >
              Healthcare Network Visuals
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Representative Unsplash category imagery paired with active NTR District facilities
            </p>
          </div>
        </div>

        {/* Category Filter Tabs */}
        <div className="flex flex-wrap items-center gap-1.5">
          <button
            type="button"
            onClick={() => setActiveTab("ALL")}
            className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
              activeTab === "ALL"
                ? "bg-blue-600 text-white shadow-xs"
                : "border border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
            }`}
          >
            Network Overview
          </button>

          {MEDIA_CATEGORIES.map((cat) => (
            <button
              key={cat.key}
              type="button"
              onClick={() => setActiveTab(cat.key)}
              className={`rounded-full px-3 py-1 text-xs font-semibold transition ${
                activeTab === cat.key
                  ? "bg-blue-600 text-white shadow-xs"
                  : "border border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
              }`}
            >
              {cat.shortLabel}
            </button>
          ))}
        </div>
      </div>

      {/* Facility-linked Cards OR Selected Category Visuals */}
      {filteredFacilityCards.length > 0 ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {filteredFacilityCards.map(
            ({ facility, categoryKey, categoryLabel, image }) => (
              <div
                key={facility.id}
                className="mr-card-subtle flex flex-col overflow-hidden rounded-xl p-2.5 transition hover:border-blue-400/45"
              >
                <HealthcareImage
                  category={categoryLabel}
                  image={image}
                  loadingOverride={!loadedKeys[categoryKey]}
                  aspectClass="aspect-[16/10]"
                  badge={
                    facility.is_warehouse ? "Warehouse Depot" : categoryLabel
                  }
                  alt={`${categoryLabel} reference visual for ${facility.name}`}
                  compact
                />

                <div className="mt-2.5 px-1 pb-0.5">
                  <div className="flex items-start justify-between gap-2">
                    <p className="truncate text-sm font-bold text-slate-900 dark:text-white">
                      {facility.name}
                    </p>
                    {facility.is_warehouse && (
                      <Warehouse
                        size={14}
                        className="mt-0.5 shrink-0 text-amber-600 dark:text-amber-300"
                      />
                    )}
                  </div>
                  <p className="mt-0.5 truncate text-xs text-slate-500 dark:text-slate-400">
                    {facility.type}
                  </p>
                  <div className="mt-1.5 flex items-center justify-between gap-2 text-[11px] text-slate-500 dark:text-slate-400">
                    <span className="inline-flex items-center gap-1 truncate">
                      <MapPin
                        size={11}
                        className="shrink-0 text-blue-600 dark:text-cyan-400"
                      />
                      {facility.area || "NTR District"}
                    </span>
                    <span className="num-tabular shrink-0 rounded-md bg-[var(--mr-surface)] px-1.5 py-0.5 text-[10px] font-semibold ring-1 ring-[var(--mr-border)]">
                      {facility.id}
                    </span>
                  </div>
                </div>
              </div>
            )
          )}
        </div>
      ) : activeTab !== "ALL" && activeCategoryMeta ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-3">
          {(fallbackCategoryPool.length > 0
            ? fallbackCategoryPool.slice(0, 3)
            : [null, null, null]
          ).map((img, idx) => (
            <HealthcareImage
              key={img?.id || `${activeCategoryMeta.key}-${idx}`}
              category={activeCategoryMeta.label}
              image={img}
              loadingOverride={!loadedKeys[activeCategoryMeta.key]}
              aspectClass="aspect-[16/10]"
              badge={activeCategoryMeta.label}
              alt={`${activeCategoryMeta.label} reference photograph`}
            />
          ))}
        </div>
      ) : facilitiesLoading ? (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {Array.from({ length: 4 }).map((_, idx) => (
            <div
              key={idx}
              className="mr-card-subtle h-52 animate-pulse rounded-xl p-2.5"
            />
          ))}
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
          {MEDIA_CATEGORIES.slice(0, 4).map((cat) => (
            <HealthcareImage
              key={cat.key}
              category={cat.label}
              image={(categoryImages[cat.key] || [])[0] || null}
              loadingOverride={!loadedKeys[cat.key]}
              aspectClass="aspect-[16/10]"
              badge={cat.label}
              compact
            />
          ))}
        </div>
      )}
    </section>
  );
}
