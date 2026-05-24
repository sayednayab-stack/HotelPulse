"use client";

import { useState, useEffect } from "react";
import { Signal } from "@/types";
import { api } from "@/lib/api-client";
import { cn, signalCategoryColor, formatDateTime, formatDate } from "@/lib/utils";
import {
  Radio, ExternalLink, Zap, Loader2,
  X, Building2, Sparkles, ChevronRight,
} from "lucide-react";

interface SignalFeedProps {
  signals: Signal[];
  onPoll?: (sourceType: string) => void;
  loadingSource?: string;
}

const SOURCES = [
  { id: "sports",    label: "Sports",    icon: "🏏", color: "hover:border-blue-300 hover:bg-blue-50",     dot: "bg-blue-500"   },
  { id: "festivals", label: "Festivals", icon: "🪔", color: "hover:border-purple-300 hover:bg-purple-50", dot: "bg-purple-500" },
  { id: "news",      label: "News",      icon: "📰", color: "hover:border-cyan-300 hover:bg-cyan-50",      dot: "bg-cyan-500"   },
  { id: "weather",   label: "Weather",   icon: "🌤️", color: "hover:border-amber-300 hover:bg-amber-50",   dot: "bg-amber-500"  },
  { id: "social",    label: "Social",    icon: "📱", color: "hover:border-rose-300 hover:bg-rose-50",      dot: "bg-rose-500"   },
];

export function SignalFeed({ signals, onPoll, loadingSource }: SignalFeedProps) {
  const [selected, setSelected] = useState<Signal | null>(null);

  return (
    <div className="space-y-4">
      {/* Source polling buttons */}
      <div className="grid grid-cols-2 gap-1.5">
        {SOURCES.map((source) => {
          const isLoading = loadingSource === source.id;
          return (
            <button
              key={source.id}
              onClick={() => onPoll?.(source.id)}
              disabled={isLoading}
              className={cn(
                "flex items-center gap-2 rounded-lg border border-gray-200 px-3 py-2 text-xs font-medium text-gray-700 transition-all disabled:opacity-60",
                source.color
              )}
            >
              <span className="text-sm leading-none">{source.icon}</span>
              <span className="flex-1 text-left">{source.label}</span>
              {isLoading ? (
                <Loader2 className="h-3 w-3 animate-spin text-gray-400 flex-shrink-0" />
              ) : (
                <Zap className="h-3 w-3 text-gray-300 flex-shrink-0" />
              )}
            </button>
          );
        })}
      </div>

      {/* Signal list */}
      {signals.length === 0 ? (
        <div className="py-8 text-center">
          <div className="mx-auto w-12 h-12 rounded-xl bg-gray-100 flex items-center justify-center mb-3">
            <Radio className="h-6 w-6 text-gray-300" />
          </div>
          <p className="text-sm font-medium text-gray-600">No signals yet</p>
          <p className="text-xs text-gray-400 mt-1">
            Tap a source above to fetch demand signals
          </p>
        </div>
      ) : (
        <div className="space-y-1.5 max-h-72 overflow-y-auto">
          {signals.map((signal) => (
            <SignalCard
              key={signal.id}
              signal={signal}
              onClick={() => setSelected(signal)}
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
/* SignalCard — clickable card with timestamp footer                   */
/* ------------------------------------------------------------------ */

function SignalCard({ signal, onClick }: { signal: Signal; onClick: () => void }) {
  const sourceName = getRawSource(signal) ?? signal.category;
  const timestamp = formatDateTime(signal.event_start_date ?? signal.detected_at);

  return (
    <button
      onClick={onClick}
      className="group w-full text-left rounded-lg border border-gray-100 p-3 hover:border-brand-200 hover:bg-brand-50/40 transition-colors"
    >
      <div className="flex items-start justify-between gap-2">
        <div className="min-w-0 flex-1">
          <p className="text-xs font-medium text-gray-900 truncate">{signal.title}</p>
          {signal.description && (
            <p className="mt-0.5 text-[11px] text-gray-500 line-clamp-2">
              {signal.description}
            </p>
          )}
          <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
            <span
              className={cn(
                "inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium",
                signalCategoryColor(signal.category)
              )}
            >
              {signal.category}
            </span>
            {signal.expected_impact_pct != null && (
              <span className="text-[10px] font-semibold text-pulse-600">
                +{signal.expected_impact_pct}% impact
              </span>
            )}
            {signal.city && (
              <span className="text-[10px] text-gray-400">📍 {signal.city}</span>
            )}
          </div>
        </div>
        <ChevronRight className="h-3.5 w-3.5 text-gray-300 group-hover:text-brand-400 flex-shrink-0 mt-0.5 transition-colors" />
      </div>

      {/* Footer: source · published date-time */}
      <div className="mt-2 flex items-center justify-between text-[10px] text-gray-400">
        <span className="truncate max-w-[110px]">{sourceName}</span>
        <span className="shrink-0 ml-1">{timestamp}</span>
      </div>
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

  const sourceName = getRawSource(signal) ?? signal.category;
  const timestamp = formatDateTime(signal.event_start_date ?? signal.detected_at);
  const confidencePct =
    signal.confidence != null ? Math.round(signal.confidence * 100) : null;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="relative w-full max-w-2xl max-h-[90vh] overflow-y-auto rounded-2xl bg-white shadow-2xl animate-slide-up">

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
                {signal.category}
              </span>
              <span>{sourceName}</span>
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
                <p className="mt-1 text-sm font-semibold text-gray-800">
                  {signal.city ?? "—"}
                </p>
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

/* ------------------------------------------------------------------ */
/* Helpers                                                             */
/* ------------------------------------------------------------------ */

function getRawSource(signal: Signal): string | undefined {
  const raw = signal.raw_data as Record<string, unknown> | undefined;
  const src = raw?.source;
  return typeof src === "string" && src ? src : undefined;
}
