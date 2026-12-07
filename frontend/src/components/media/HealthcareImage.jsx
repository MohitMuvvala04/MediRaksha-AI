import { useEffect, useState } from "react";
import {
  Building2,
  Camera,
  ExternalLink,
  Hospital,
  Pill,
  Stethoscope,
  Warehouse,
} from "lucide-react";

import {
  fetchHealthcareImages,
  normalizeMediaCategory,
} from "../../services/mediaService";

const CATEGORY_FALLBACK_STYLES = {
  hospital: {
    Icon: Hospital,
    gradient:
      "from-blue-600/15 via-cyan-500/10 to-slate-100 dark:from-blue-500/20 dark:via-cyan-500/10 dark:to-[#0a192f]",
    iconClass: "text-blue-600 dark:text-cyan-300",
  },
  healthcare_facility: {
    Icon: Building2,
    gradient:
      "from-emerald-500/15 via-teal-500/10 to-slate-100 dark:from-emerald-500/20 dark:via-teal-500/10 dark:to-[#0a192f]",
    iconClass: "text-emerald-600 dark:text-emerald-300",
  },
  pharmacy: {
    Icon: Pill,
    gradient:
      "from-indigo-500/15 via-blue-500/10 to-slate-100 dark:from-indigo-500/20 dark:via-blue-500/10 dark:to-[#0a192f]",
    iconClass: "text-indigo-600 dark:text-blue-300",
  },
  pharmaceutical_warehouse: {
    Icon: Warehouse,
    gradient:
      "from-amber-500/15 via-orange-500/10 to-slate-100 dark:from-amber-500/20 dark:via-orange-500/10 dark:to-[#0a192f]",
    iconClass: "text-amber-600 dark:text-amber-300",
  },
  healthcare_professionals: {
    Icon: Stethoscope,
    gradient:
      "from-cyan-500/15 via-blue-600/10 to-slate-100 dark:from-cyan-500/20 dark:via-blue-500/10 dark:to-[#0a192f]",
    iconClass: "text-cyan-700 dark:text-cyan-300",
  },
};

function FallbackVisual({ meta, compact }) {
  const style =
    CATEGORY_FALLBACK_STYLES[meta.key] ||
    CATEGORY_FALLBACK_STYLES.healthcare_facility;
  const Icon = style.Icon;

  return (
    <div
      className={`flex h-full w-full flex-col items-center justify-center bg-gradient-to-br p-4 text-center ${style.gradient}`}
    >
      <div
        className={`flex items-center justify-center rounded-2xl border border-white/60 bg-white/80 shadow-xs dark:border-white/10 dark:bg-[#0d1f3a]/85 ${
          compact ? "h-10 w-10" : "h-12 w-12"
        } ${style.iconClass}`}
      >
        <Icon size={compact ? 19 : 22} />
      </div>
      <p className="mt-2.5 text-xs font-semibold text-slate-700 dark:text-slate-200">
        {meta.label}
      </p>
      {!compact && (
        <p className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
          Representative healthcare visual
        </p>
      )}
    </div>
  );
}

/**
 * Theme-aware Unsplash image wrapper with lazy loading, skeleton placeholder,
 * resilient fallback visual, and required photographer + Unsplash attribution.
 */
export default function HealthcareImage({
  category = "Hospital",
  image = null,
  imageIndex = 0,
  loadingOverride = false,
  aspectClass = "aspect-[16/10]",
  alt,
  badge,
  compact = false,
  className = "",
}) {
  const meta = normalizeMediaCategory(category);
  const hasExternalImage = image !== null && image !== undefined;
  const requestKey = `${meta.key}::${imageIndex}`;

  const [fetchedState, setFetchedState] = useState({
    key: "",
    image: null,
  });
  const [imgState, setImgState] = useState({
    url: "",
    loaded: false,
    errored: false,
  });

  useEffect(() => {
    if (hasExternalImage) return undefined;

    let active = true;

    fetchHealthcareImages({
      category: meta.label,
      perPage: Math.max(3, imageIndex + 1),
    }).then((result) => {
      if (!active) return;
      const list = result?.images || [];
      const picked = list[imageIndex] || list[0] || null;
      setFetchedState({
        key: requestKey,
        image: picked,
      });
    });

    return () => {
      active = false;
    };
  }, [hasExternalImage, meta.label, imageIndex, requestKey]);

  const activeImage = hasExternalImage
    ? image
    : fetchedState.key === requestKey
      ? fetchedState.image
      : null;

  const isLoading =
    loadingOverride || (!hasExternalImage && fetchedState.key !== requestKey);

  const imageUrl =
    activeImage?.urls?.small || activeImage?.urls?.regular || "";
  const imgLoaded = imgState.url === imageUrl && imgState.loaded;
  const imgErrored = imgState.url === imageUrl && imgState.errored;
  const showFallback = !isLoading && (!imageUrl || imgErrored);

  const photographerName =
    activeImage?.photographer?.name || "Unsplash Contributor";
  const photographerUrl = activeImage?.photographer?.profile_url;
  const photoUrl =
    activeImage?.attribution?.photo_url ||
    activeImage?.attribution?.unsplash_url ||
    "https://unsplash.com/?utm_source=mediraksha_ai&utm_medium=referral";

  return (
    <div
      className={`overflow-hidden rounded-xl border border-[var(--mr-border)] bg-[var(--mr-surface-subtle)] ${className}`}
    >
      <div className={`relative w-full overflow-hidden ${aspectClass}`}>
        {isLoading && (
          <div className="h-full w-full animate-pulse bg-slate-200/80 dark:bg-slate-800/80" />
        )}

        {!isLoading && !showFallback && (
          <>
            {!imgLoaded && (
              <div className="absolute inset-0 animate-pulse bg-slate-200/75 dark:bg-slate-800/75" />
            )}
            <img
              src={imageUrl}
              alt={alt || activeImage?.description || meta.label}
              loading="lazy"
              decoding="async"
              onLoad={() =>
                setImgState({ url: imageUrl, loaded: true, errored: false })
              }
              onError={() =>
                setImgState({ url: imageUrl, loaded: false, errored: true })
              }
              className={`h-full w-full object-cover transition-opacity duration-300 ${
                imgLoaded ? "opacity-100" : "opacity-0"
              }`}
            />
            <div className="pointer-events-none absolute inset-0 bg-gradient-to-t from-slate-950/45 via-transparent to-slate-950/15" />
          </>
        )}

        {showFallback && <FallbackVisual meta={meta} compact={compact} />}

        {badge && (
          <span className="absolute left-2.5 top-2.5 inline-flex items-center rounded-full bg-slate-950/70 px-2.5 py-0.5 text-[10px] font-semibold text-white backdrop-blur-xs ring-1 ring-white/15">
            {badge}
          </span>
        )}
      </div>

      {/* Photographer & Unsplash Attribution Footer */}
      <div className="flex items-center justify-between gap-2 border-t border-[var(--mr-border)] bg-[var(--mr-surface)] px-3 py-1.5 text-[10px] text-slate-500 dark:text-slate-400">
        {!isLoading && !showFallback ? (
          <>
            <div className="flex min-w-0 items-center gap-1.5">
              <Camera
                size={11}
                className="shrink-0 text-blue-600 dark:text-cyan-400"
              />
              <span className="truncate">
                Photo by{" "}
                {photographerUrl ? (
                  <a
                    href={photographerUrl}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="font-semibold text-slate-700 underline decoration-slate-300 underline-offset-2 hover:text-blue-600 dark:text-slate-200 dark:decoration-slate-600 dark:hover:text-cyan-300"
                  >
                    {photographerName}
                  </a>
                ) : (
                  <span className="font-semibold text-slate-700 dark:text-slate-200">
                    {photographerName}
                  </span>
                )}
              </span>
            </div>

            <a
              href={photoUrl}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex shrink-0 items-center gap-1 font-semibold text-blue-600 hover:text-blue-700 dark:text-cyan-300 dark:hover:text-cyan-200"
            >
              <span>Unsplash</span>
              <ExternalLink size={10} />
            </a>
          </>
        ) : (
          <span className="truncate">
            {isLoading
              ? `Loading ${meta.label.toLowerCase()} visual...`
              : `${meta.label} · Reference visual`}
          </span>
        )}
      </div>
    </div>
  );
}
