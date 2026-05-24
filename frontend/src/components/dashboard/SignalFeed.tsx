"use client";

import { Signal } from "@/types";
import { signalCategoryColor, formatDate } from "@/lib/utils";
import { Radio, ExternalLink, Activity } from "lucide-react";

interface SignalFeedProps {
  signals: Signal[];
  onPoll?: (sourceType: string) => void;
}

const SOURCES = [
  { id: "sports", label: "Sports", icon: "🏏" },
  { id: "festivals", label: "Festivals", icon: "🪔" },
  { id: "news", label: "News", icon: "📰" },
  { id: "weather", label: "Weather", icon: "🌤️" },
  { id: "social", label: "Social", icon: "📱" },
];

export function SignalFeed({ signals, onPoll }: SignalFeedProps) {
  return (
    <div className="space-y-3">
      {/* Source Polling Buttons */}
      <div className="grid grid-cols-2 gap-2">
        {SOURCES.map((source) => (
          <button
            key={source.id}
            onClick={() => onPoll?.(source.id)}
            className="flex items-center gap-2 rounded-lg border border-gray-200 px-3 py-2 text-sm font-medium text-gray-700 hover:border-brand-300 hover:bg-brand-50 transition-all"
          >
            <span className="text-base">{source.icon}</span>
            <span>{source.label}</span>
            <Activity className="ml-auto h-3.5 w-3.5 text-gray-400" />
          </button>
        ))}
      </div>

      {/* Signal List */}
      <div className="space-y-2 max-h-80 overflow-y-auto">
        {signals.length === 0 ? (
          <div className="py-6 text-center">
            <Radio className="mx-auto h-8 w-8 text-gray-300" />
            <p className="mt-2 text-sm text-gray-500">No signals yet</p>
            <p className="text-xs text-gray-400">
              Poll a source above to fetch demand signals
            </p>
          </div>
        ) : (
          signals.map((signal) => (
            <div
              key={signal.id}
              className="rounded-lg border border-gray-100 p-3 hover:border-gray-200 transition-colors"
            >
              <div className="flex items-start justify-between gap-2">
                <div className="min-w-0">
                  <p className="text-sm font-medium text-gray-900 truncate">
                    {signal.title}
                  </p>
                  {signal.description && (
                    <p className="mt-0.5 text-xs text-gray-500 line-clamp-2">
                      {signal.description}
                    </p>
                  )}
                  <div className="mt-1.5 flex flex-wrap items-center gap-2">
                    <span
                      className={`inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium ${signalCategoryColor(
                        signal.category
                      )}`}
                    >
                      {signal.category}
                    </span>
                    {signal.expected_impact_pct && (
                      <span className="text-xs text-gray-500">
                        {signal.expected_impact_pct}% impact
                      </span>
                    )}
                    {signal.city && (
                      <span className="text-xs text-gray-400">
                        📍 {signal.city}
                      </span>
                    )}
                  </div>
                </div>
                {signal.url && (
                  <a
                    href={signal.url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="shrink-0 rounded p-1 text-gray-400 hover:text-brand-600 hover:bg-brand-50"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                )}
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
