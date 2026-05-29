"use client";

import { useState, useEffect } from "react";
import { Signal } from "@/types";
import { api } from "@/lib/api-client";
import { cn, signalCategoryColor, formatDateTime, formatDate } from "@/lib/utils";
import {
  Radio, ExternalLink, Loader2,
  X, Building2, Sparkles, ChevronRight,
  TrendingUp, Minus,
  MapPin, Clock, BarChart3,
  Globe,
} from "lucide-react";

interface SignalFeedProps {
  signals: Signal[];
  /** Set of signal IDs that should be highlighted as newly arrived. */
  newSignalIds?: Set<string>;
}

// Source meta for icons/colors by category
const SOURCE_META: Record<string, { label: string; icon: string; borderColor: string; dotColor: string }> = {
  sports:    { label: "Sports",    icon: "🏏", borderColor: "hover:border-blue-300",    dotColor: "bg-blue-500"   },
  festivals: { label: "Festivals", icon: "🪔", borderColor: "hover:border-purple-300",  dotColor: "bg-purple-500" },
  news:      { label: "News",      icon: "📰", borderColor: "hover:border-cyan-300",    dotColor: "bg-cyan-500"   },
  weather:   { label: "Weather",   icon: "🌤️", borderColor: "hover:border-amber-300",  dotColor: "bg-amber-500"  },
  social:    { label: "Social",    icon: "📱", borderColor: "hover:border-rose-300",    dotColor: "bg-rose-500"   },
};

const CATEGORY_TO_SOURCE: Record<string, string> = {
  sports: "sports",
  festival: "festivals",
  social_media: "social",
  weather: "weather",
  geopolitical: "news",
  infrastructure: "news",
  corporate: "news",
  business: "news",
  wedding: "festivals",
};

export function SignalFeed({ signals, newSignalIds }: SignalFeedProps) {
  const [selected, setSelected] = useState<Signal | null>(null);

  return (
    <div className="space-y-3">
      {/* Signal list */}
      {signals.length === 0 ? (
        <div className="py-16 text-center">
          <div className="mx-auto w-16 h-16 rounded-2xl bg-gray-100 flex items-center justify-center mb-4">
            <Radio className="h-8 w-8 text-gray-300" />
          </div>
          <p className="text-base font-semibold text-gray-600">No signals yet</p>
          <p className="text-sm text-gray-400 mt-1.5 max-w-xs mx-auto">
            Signals will appear here once they are detected from connected data sources
          </p>
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-3">
          {signals.map((signal, idx) => (
            <SignalCard
              key={signal.id}
              signal={signal}
              onClick={() => setSelected(signal)}
              isNew={newSignalIds?.has(signal.id)}
              index={idx}
            />
          ))}
        </div>
      )}

      {selected && (
        <SignalModal signal={selected} onClose={() => setSelected(null)} />
      )}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* Hotel impact reason helper                                          */
/* ------------------------------------------------------------------ */

function getHotelImpactReason(signal: Signal): string {
  const city = signal.city || "your area";
  const cat = signal.category ?? "other";
  const title = signal.title || "";
  const title_lower = title.toLowerCase();

  // ── Keyword-specific overrides (most specific first) ───────────
  if (title_lower.includes("ipl") || title_lower.includes("cricket")) {
    return `Cricket fans traveling to ${city} for this match will drive hotel demand near the stadium, with guests booking pre-match stays and post-match celebrations.`;
  }
  if (cat === "sports" && signal.description?.toLowerCase().includes("stadium")) {
    return `Sports fans converging on ${city} for this event will fill nearby hotels, with peak occupancy on match days and surrounding dates.`;
  }
  if (cat === "wedding" || title_lower.includes("wedding") || title_lower.includes("muhurat") || title_lower.includes("vivaah")) {
    return `Wedding season brings family groups booking bulk room blocks, premium suites for the couple, and extended stays for pre-wedding festivities.`;
  }
  if (title_lower.includes("conference") || title_lower.includes("summit") || title_lower.includes("expo")) {
    return `Business travelers and delegates attending this event require corporate accommodations, driving weekday occupancy and premium room bookings.`;
  }
  if (cat === "social_media") {
    return `Social media buzz is driving last-minute bookings, short-stay leisure demand, and a surge in digital-native traveler inquiries.`;
  }
  if (cat === "weather") {
    return `Weather conditions may disrupt travel plans, causing extended hotel stays, increased demand near transit hubs, and higher ancillary spend.`;
  }
  if (cat === "infrastructure") {
    return `Infrastructure development boosts business travel connectivity, construction crew accommodation demand, and long-term investor visits.`;
  }
  if (cat === "geopolitical") {
    return `Diplomatic and governmental activity increases delegation hotel stays, security personnel accommodation, and premium corporate bookings.`;
  }
  if (cat === "corporate" || cat === "business") {
    return `${city} hotels will see increased corporate travel bookings, meeting space demand, and extended weekday stays from attending professionals.`;
  }
  if (cat === "tourism") {
    return `Tourist influx to ${city} during this period increases demand across all hotel categories, especially leisure and heritage properties.`;
  }
  if (cat === "academic") {
    return `Academic events bring students, parents, and faculty, filling mid-range and budget hotel inventory near campuses and convention venues.`;
  }
  if (cat === "health") {
    return `Health-related events drive demand for medical tourism accommodations, long-stay packages, and recovery-focused hospitality services.`;
  }
  if (cat === "festival") {
    return `Festival celebrations drive domestic tourism across segments — families, couples, and groups book hotels for get-togethers and extended holiday stays.`;
  }
  if (cat === "sports") {
    return `Sports fans and attendees traveling to ${city} for this event will significantly increase hotel occupancy near the venue and surrounding areas.`;
  }

  // ── Default (other / unknown categories) ───────────────────────
  if (cat === "other" && !signal.description) {
    return `This event is expected to attract visitors to ${city}, increasing overall hotel demand and booking activity during the period.`;
  }
  return `This event in ${city} is projected to increase visitor footfall, driving higher hotel demand, room bookings, and ancillary revenue streams.`;
}

/* ------------------------------------------------------------------ */
/* Trend indicator helper                                              */
/* ------------------------------------------------------------------ */

function TrendBadge({ pct }: { pct: number }) {
  if (pct >= 20) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-[11px] font-semibold text-red-600">
        <TrendingUp className="h-3 w-3" />
        Surge
      </span>
    );
  }
  if (pct >= 10) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-orange-50 px-2 py-0.5 text-[11px] font-semibold text-orange-600">
        <TrendingUp className="h-3 w-3" />
        Rising
      </span>
    );
  }
  if (pct >= 5) {
    return (
      <span className="inline-flex items-center gap-1 rounded-full bg-yellow-50 px-2 py-0.5 text-[11px] font-semibold text-yellow-600">
        <TrendingUp className="h-3 w-3" />
        Moderate
      </span>
    );
  }
  return (
    <span className="inline-flex items-center gap-1 rounded-full bg-gray-50 px-2 py-0.5 text-[11px] font-semibold text-gray-500">
      <Minus className="h-3 w-3" />
      Low
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* Engagement score bars                                               */
/* ------------------------------------------------------------------ */

function EngagementScore({ signal }: { signal: Signal }) {
  const strength = signal.signal_strength ?? signal.confidence ?? 0;
  const bars = Math.round((strength || 0.5) * 5);

  return (
    <div className="flex items-center gap-1.5" title={`Signal strength: ${Math.round(strength * 100)}%`}>
      <BarChart3 className="h-3 w-3 text-gray-400" />
      <div className="flex gap-[2px]">
        {Array.from({ length: 5 }).map((_, i) => (
          <div
            key={i}
            className={cn(
              "h-2.5 w-1 rounded-full transition-colors",
              i < bars ? "bg-brand-500" : "bg-gray-200"
            )}
          />
        ))}
      </div>
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* CoverImage — incident cover photo with emoji icon fallback          */
/* ------------------------------------------------------------------ */

function CoverImage({ signal, isNew, sourceIcon }: { signal: Signal; isNew?: boolean; sourceIcon: string }) {
  const [showImage, setShowImage] = useState(!!signal.image_url);

  // When a cover image URL is available, show it as a medium-sized thumbnail
  if (showImage && signal.image_url) {
    return (
      <div className={cn(
        "relative shrink-0 overflow-hidden rounded-xl border",
        isNew ? "border-brand-200" : "border-gray-100",
        "w-28 h-20 sm:w-32 sm:h-24"  // 112x80 → 128x96 on sm+
      )}>
        <img
          src={signal.image_url}
          alt={signal.title}
          className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
          onError={() => setShowImage(false)}
          loading="lazy"
        />
        {/* Gradient overlay at bottom for depth */}
        <div className="absolute inset-x-0 bottom-0 h-8 bg-gradient-to-t from-black/20 to-transparent" />
      </div>
    );
  }

  // Fallback: show category emoji icon (same size as the original SourceIcon)
  return (
    <div className={cn(
      "flex h-10 w-10 shrink-0 items-center justify-center rounded-xl border text-lg transition-colors",
      isNew ? "border-brand-200 bg-brand-100" : "border-gray-100 bg-gray-50 group-hover:bg-white"
    )}>
      {sourceIcon}
    </div>
  );
}

/* ------------------------------------------------------------------ */
/* SourceLink — compact source name + URL with truncation              */
/* ------------------------------------------------------------------ */

function SourceLink({ signal, onClick }: { signal: Signal; onClick?: (e: React.MouseEvent) => void }) {
  if (!signal.source_name_display && !signal.source_url) return null;

  const name = signal.source_url ? (
    <a
      href={signal.source_url}
      target="_blank"
      rel="noopener noreferrer"
      onClick={onClick}
      className="inline-flex items-center gap-1 text-gray-500 hover:text-brand-600 transition-colors"
    >
      <span className="truncate max-w-[140px]">{signal.source_name_display || new URL(signal.source_url).hostname}</span>
      <ExternalLink className="h-3 w-3 shrink-0" />
    </a>
  ) : (
    <span className="text-gray-400">{signal.source_name_display}</span>
  );

  return (
    <span className="flex items-center gap-1 text-[11px]">
      <Globe className="h-3 w-3 text-gray-400" />
      {name}
    </span>
  );
}

/* ------------------------------------------------------------------ */
/* SignalCard — full-width card with rich detail                       */
/* ------------------------------------------------------------------ */

function SignalCard({ signal, onClick, isNew, index }: { signal: Signal; onClick: () => void; isNew?: boolean; index: number }) {
  const mapped = CATEGORY_TO_SOURCE[signal.category ?? "other"] ?? "other";
  const sourceMeta = SOURCE_META[mapped];
  const sourceName = sourceMeta?.label ?? signal.category;
  const sourceIcon = sourceMeta?.icon ?? "📡";
  const timestamp = formatDateTime(signal.event_start_date ?? signal.detected_at);
  const impactPct = signal.expected_impact_pct ?? 0;
  const confidencePct = signal.confidence != null ? Math.round(signal.confidence * 100) : null;

  return (
    <button
      onClick={onClick}
      className={cn(
        "group relative w-full text-left rounded-xl border bg-white p-5 transition-all duration-200",
        "hover:shadow-lg hover:-translate-y-0.5 hover:border-gray-300",
        isNew
          ? "border-brand-300 bg-brand-50/60 shadow-sm animate-pulse-once"
          : "border-gray-200 shadow-sm",
        `animate-slide-up-sm stagger-${Math.min(index + 1, 8)}`
      )}
      style={{ animationDelay: `${index * 40}ms` }}
    >
      {/* Top row: cover image (or icon fallback) + title + meta */}
      <div className="flex items-start gap-4">
        {/* Incident cover photo with emoji fallback */}
        <CoverImage signal={signal} isNew={isNew} sourceIcon={sourceIcon} />

        {/* Content */}
        <div className="min-w-0 flex-1">
          <div className="flex items-start justify-between gap-3">
            <div className="min-w-0 flex-1">
              <p className="text-sm font-semibold text-gray-900 leading-snug line-clamp-1 group-hover:text-brand-700 transition-colors">
                {signal.title}
              </p>
              {signal.description && (
                <p className="mt-1 text-xs text-gray-500 line-clamp-2 leading-relaxed">
                  {signal.description}
                </p>
              )}
              {/* Hotel impact reason */}
              <p className="mt-2 text-[11px] text-gray-400 italic leading-relaxed line-clamp-2 border-l-2 border-brand-200 pl-2.5">
                {getHotelImpactReason(signal)}
              </p>
            </div>
            <ChevronRight className="h-4 w-4 text-gray-300 group-hover:text-brand-400 group-hover:translate-x-0.5 flex-shrink-0 mt-0.5 transition-all" />
          </div>

          {/* Meta tags row */}
          <div className="mt-3 flex flex-wrap items-center gap-2">
            {/* Category badge */}
            <span className={cn(
              "inline-flex items-center rounded-full px-2.5 py-0.5 text-[11px] font-semibold",
              signalCategoryColor(signal.category)
            )}>
              {sourceIcon} {sourceName}
            </span>

            {/* Trend badge */}
            <TrendBadge pct={impactPct} />

            {/* Impact percentage */}
            <span className={cn(
              "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-[11px] font-semibold",
              impactPct >= 15 ? "bg-red-50 text-red-700" :
              impactPct >= 8 ? "bg-orange-50 text-orange-700" :
              "bg-blue-50 text-blue-700"
            )}>
              <TrendingUp className="h-3 w-3" />
              +{impactPct}% impact
            </span>
          </div>

          {/* Source link row */}
          <div className="mt-2">
            <SourceLink signal={signal} onClick={(e: React.MouseEvent) => e.stopPropagation()} />
          </div>
        </div>
      </div>

      {/* Bottom row: metrics */}
      <div className="mt-4 flex flex-wrap items-center gap-x-4 gap-y-2 text-[11px] text-gray-500">
        {/* Engagement score */}
        <EngagementScore signal={signal} />

        {/* Confidence */}
        {confidencePct != null && (
          <span className="flex items-center gap-1">
            <BarChart3 className="h-3 w-3 text-gray-400" />
            {confidencePct}% confidence
          </span>
        )}

        {/* City — always shown, uppercase, with VIGOROUS badge for high-impact cities */}
        <span className="flex items-center gap-1.5">
          {signal.city ? (
            <MapPin className="h-3 w-3 text-gray-400 shrink-0" />
          ) : (
            <Globe className="h-3 w-3 text-gray-400 shrink-0" />
          )}
          <span className="font-bold text-gray-800 uppercase tracking-wider text-[12px]">
            {signal.city || "All India"}
          </span>
          {impactPct >= 15 && (
            <span className="inline-flex items-center gap-0.5 rounded-full bg-red-50 px-1.5 py-0.5 text-[9px] font-bold text-red-700 uppercase tracking-widest border border-red-200">
              <TrendingUp className="h-2.5 w-2.5" />
              VIGOROUS
            </span>
          )}
          {signal.state && (
            <span className="text-gray-400 text-[11px]">
              {signal.state}
            </span>
          )}
        </span>

        {/* Timestamp */}
        <span className="flex items-center gap-1 ml-auto">
          <Clock className="h-3 w-3 text-gray-400" />
          <span className="truncate max-w-[160px]">{timestamp}</span>
        </span>

        {/* New badge */}
        {isNew && (
          <span className="inline-flex items-center rounded-full bg-brand-100 px-2 py-0.5 text-[10px] font-bold text-brand-700 uppercase tracking-wider">
            New
          </span>
        )}
      </div>

      {/* Bottom accent bar for new items */}
      {isNew && (
        <div className="absolute bottom-0 left-4 right-4 h-0.5 rounded-full bg-gradient-to-r from-brand-400 to-brand-600 animate-slide-in" />
      )}
    </button>
  );
}

/* ------------------------------------------------------------------ */
/* SignalModal — full-screen detail + hotel impact + action plan       */
/* ------------------------------------------------------------------ */

function SignalModal({ signal, onClose }: { signal: Signal; onClose: () => void }) {
  const [planLoading, setPlanLoading] = useState(false);
  const [plan, setPlan] = useState<string | null>(null);
  const [planError, setPlanError] = useState<string | null>(null);
  const [heroError, setHeroError] = useState(false);

  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === "Escape") onClose();
    }
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  async function getActionPlan() {
    setPlanLoading(true);
    setPlanError(null);
    try {
      const result = await api.signals.actionPlan(signal.id);
      setPlan(result.plan);
    } catch {
      setPlanError("Could not generate action plan. Please try again.");
    } finally {
      setPlanLoading(false);
    }
  }

  const mapped = CATEGORY_TO_SOURCE[signal.category ?? "other"] ?? "other";
  const sourceMeta = SOURCE_META[mapped];
  const sourceName = sourceMeta?.label ?? signal.category;
  const sourceIcon = sourceMeta?.icon ?? "📡";
  const timestamp = formatDateTime(signal.event_start_date ?? signal.detected_at);
  const confidencePct =
    signal.confidence != null ? Math.round(signal.confidence * 100) : null;

  return (      <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4 animate-fade-in"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="relative w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl bg-white shadow-2xl animate-scale-in">

        {/* Hero cover image */}
        {signal.image_url && !heroError ? (
          <div className="relative h-56 sm:h-64 w-full overflow-hidden rounded-t-2xl bg-gray-100">
            <img
              src={signal.image_url}
              alt={signal.title}
              className="h-full w-full object-cover"
              onError={() => setHeroError(true)}
            />
            {/* Dark gradient overlay for text legibility */}
            <div className="absolute inset-0 bg-gradient-to-t from-black/60 via-black/10 to-transparent" />
          </div>
        ) : null}

        {/* Header */}
        <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-gray-100 bg-white px-6 py-4">
          <div className="min-w-0">
            <h2 className="text-base font-semibold text-gray-900 leading-snug">
              {signal.title}
            </h2>
            <div className="mt-1.5 flex flex-wrap items-center gap-2 text-xs text-gray-400">
              <span
                className={cn(
                  "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium",
                  signalCategoryColor(signal.category)
                )}
              >
                {sourceIcon} {sourceName}
              </span>
              <span>·</span>
              <span>{timestamp}</span>
            </div>
          </div>
          <button
            onClick={onClose}
            aria-label="Close"
            className="rounded-lg p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors flex-shrink-0"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        {/* Body */}
        <div className="px-6 py-5 space-y-5">

          {/* Source info row */}
          {(signal.source_name_display || signal.source_logo_url) && (
            <div className="flex items-center gap-3 rounded-xl border border-gray-100 bg-gray-50/50 px-4 py-3">
              {signal.source_logo_url ? (
                <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-gray-200 bg-white overflow-hidden">
                  <img
                    src={signal.source_logo_url}
                    alt={signal.source_name_display || ""}
                    className="h-5 w-5 object-contain"
                  />
                </div>
              ) : (
                <Globe className="h-4 w-4 text-gray-400" />
              )}
              <div className="min-w-0 flex-1">
                <p className="text-xs font-medium text-gray-700">
                  {signal.source_name_display || "Source"}
                </p>
                {signal.source_url && (
                  <a
                    href={signal.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1 text-[11px] text-brand-600 hover:text-brand-700"
                  >
                    <span className="truncate max-w-[300px]">{signal.source_url}</span>
                    <ExternalLink className="h-3 w-3 shrink-0" />
                  </a>
                )}
              </div>
            </div>
          )}

          {/* Description / body text */}
          {signal.description && (
            <div>
              <p className="text-[11px] font-semibold uppercase tracking-wide text-gray-400 mb-1.5">
                Description
              </p>
              <p className="text-sm text-gray-700 leading-relaxed">
                {signal.description}
              </p>
            </div>
          )}

          {/* Original article link */}
          {signal.url && (
            <a
              href={signal.url}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center gap-1.5 text-xs font-medium text-brand-600 hover:text-brand-700"
            >
              <ExternalLink className="h-3.5 w-3.5" />
              View original article
            </a>
          )}

          {/* Hotel Impact */}
          <div className="rounded-xl border border-gray-200 bg-gray-50 p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-gray-400 mb-3 flex items-center gap-1.5">
              <Building2 className="h-3.5 w-3.5" />
              Hotel Impact
            </p>
            {/* Impact reason — contextual explanation */}
            <div className="mb-4 rounded-lg border border-brand-100 bg-brand-50/60 px-3.5 py-2.5">
              <p className="text-xs text-brand-800 leading-relaxed flex items-start gap-2">
                <Sparkles className="h-3.5 w-3.5 text-brand-500 mt-0.5 shrink-0" />
                <span>{getHotelImpactReason(signal)}</span>
              </p>
            </div>
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <div className="text-center">
                <p className="text-[10px] text-gray-400 uppercase tracking-wide font-semibold">
                  Occupancy Lift
                </p>
                <p className="mt-1 text-lg font-bold text-pulse-600">
                  {signal.expected_impact_pct != null
                    ? `+${signal.expected_impact_pct}%`
                    : "—"}
                </p>
              </div>
              <div className="text-center">
                <p className="text-[10px] text-gray-400 uppercase tracking-wide font-semibold">
                  City
                </p>
                <p className="mt-1 text-sm font-bold text-brand-700 uppercase tracking-wider">
                  {signal.city || "All India"}
                </p>
                {(signal.expected_impact_pct ?? 0) >= 15 && (
                  <span className="inline-flex items-center gap-0.5 rounded-full bg-red-50 px-1.5 py-0.5 mt-1 text-[9px] font-bold text-red-700 uppercase tracking-widest border border-red-200">
                    <TrendingUp className="h-2.5 w-2.5" />
                    VIGOROUS BOOKINGS
                  </span>
                )}
              </div>
              <div className="text-center">
                <p className="text-[10px] text-gray-400 uppercase tracking-wide font-semibold">
                  Peak Window
                </p>
                <p className="mt-1 text-xs font-medium text-gray-700">
                  {signal.event_start_date ? formatDate(signal.event_start_date) : "—"}
                  {signal.event_end_date &&
                    signal.event_end_date !== signal.event_start_date && (
                      <span className="block text-gray-400">
                        → {formatDate(signal.event_end_date)}
                      </span>
                    )}
                </p>
              </div>
              <div className="text-center">
                <p className="text-[10px] text-gray-400 uppercase tracking-wide font-semibold">
                  Confidence
                </p>
                <p className="mt-1 text-lg font-bold text-brand-600">
                  {confidencePct != null ? `${confidencePct}%` : "—"}
                </p>
              </div>
            </div>
          </div>

          {/* Engagement Score */}
          <div className="rounded-xl border border-gray-200 bg-gray-50 p-4">
            <p className="text-[11px] font-semibold uppercase tracking-wide text-gray-400 mb-3 flex items-center gap-1.5">
              <BarChart3 className="h-3.5 w-3.5" />
              Engagement Score
            </p>
            <div className="flex items-center gap-4">
              <div className="flex gap-[3px]">
                {Array.from({ length: 5 }).map((_, i) => {
                  const strength = signal.signal_strength ?? signal.confidence ?? 0.5;
                  const bars = Math.round(strength * 5);
                  return (
                    <div
                      key={i}
                      className={cn(
                        "h-8 w-2 rounded-full transition-colors",
                        i < bars ? "bg-brand-500" : "bg-gray-200"
                      )}
                    />
                  );
                })}
              </div>
              <div>
                <p className="text-xs font-semibold text-gray-700">
                  {signal.signal_strength != null
                    ? `${Math.round(signal.signal_strength * 100)}% strength`
                    : signal.confidence != null
                    ? `${Math.round(signal.confidence * 100)}% confidence`
                    : "No engagement data"}
                </p>
              </div>
            </div>
          </div>

          {/* Action plan section */}
          {!plan && !planLoading && (
            <button
              onClick={getActionPlan}
              className="flex w-full items-center justify-center gap-2 rounded-xl bg-brand-600 px-4 py-3 text-sm font-semibold text-white hover:bg-brand-700 transition-colors"
            >
              <Sparkles className="h-4 w-4" />
              Get Action Plan
            </button>
          )}

          {planLoading && (
            <div className="flex items-center justify-center gap-2 py-4">
              <Loader2 className="h-5 w-5 animate-spin text-brand-500" />
              <span className="text-sm text-gray-500">Generating action plan…</span>
            </div>
          )}

          {planError && (
            <p className="text-center text-sm text-red-500 py-2">{planError}</p>
          )}

          {plan && (
            <div className="rounded-xl border border-brand-100 bg-brand-50 px-4 py-4">
              <div className="flex items-center gap-1.5 mb-2">
                <Sparkles className="h-3.5 w-3.5 text-brand-600" />
                <p className="text-[11px] font-semibold text-brand-700 uppercase tracking-wide">
                  AI Action Plan
                </p>
              </div>
              <p className="text-xs text-brand-800 leading-relaxed whitespace-pre-line">
                {plan}
              </p>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
