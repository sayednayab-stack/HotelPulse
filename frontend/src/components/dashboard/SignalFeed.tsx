"use client";

import { Signal } from "@/types";
import { signalCategoryColor } from "@/lib/utils";
import { Radio, ExternalLink, Zap, Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

interface SignalFeedProps {
  signals: Signal[];
  onPoll?: (sourceType: string) => void;
  loadingSource?: string;
}

const SOURCES = [
  { id: "sports",    label: "Sports",    icon: "🏏", color: "hover:border-blue-300 hover:bg-blue-50",   dot: "bg-blue-500"   },
  { id: "festivals", label: "Festivals", icon: "🪔", color: "hover:border-purple-300 hover:bg-purple-50", dot: "bg-purple-500" },
  { id: "news",      label: "News",      icon: "📰", color: "hover:border-cyan-300 hover:bg-cyan-50",    dot: "bg-cyan-500"   },
  { id: "weather",   label: "Weather",   icon: "🌤️", color: "hover:border-amber-300 hover:bg-amber-50",  dot: "bg-amber-500"  },
  { id: "social",    label: "Social",    icon: "📱", color: "hover:border-rose-300 hover:bg-rose-50",    dot: "bg-rose-500"   },
];

export function SignalFeed({ signals, onPoll, loadingSource }: SignalFeedProps) {
  return (
    <div className="space-y-4">
      {/* Source Polling Buttons */}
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

      {/* Signal List */}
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
            <div
              key={signal.id}
              className="group rounded-lg border border-gray-100 p-3 hover:border-gray-200 hover:bg-gray-50 transition-colors"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-medium text-gray-900 truncate">{signal.title}</p>
                  {signal.description && (
                    <p className="mt-0.5 text-[11px] text-gray-500 line-clamp-2">{signal.description}</p>
                  )}
                  <div className="mt-1.5 flex flex-wrap items-center gap-1.5">
                    <span className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-[10px] font-medium", signalCategoryColor(signal.category))}>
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
                {signal.url && (
                  <a
                    href={signal.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="flex-shrink-0 rounded p-1 text-gray-300 hover:text-brand-600 hover:bg-brand-50 opacity-0 group-hover:opacity-100 transition-all"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
