"use client";

import { useState } from "react";
import { SurgeAlert } from "@/types";
import { cn, formatDate, formatConfidence, formatPct } from "@/lib/utils";
import {
  AlertTriangle,
  TrendingUp,
  Clock,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  Target,
} from "lucide-react";

interface AlertCardProps {
  alert: SurgeAlert;
  onAcknowledge?: () => void;
}

export function AlertCard({ alert, onAcknowledge }: AlertCardProps) {
  const [expanded, setExpanded] = useState(false);
  const confidence = formatConfidence(alert.confidence_level, alert.confidence_pct);

  const confidenceBorder = {
    high: "border-l-green-500",
    medium: "border-l-yellow-500",
    low: "border-l-red-500",
  }[alert.confidence_level];

  return (
    <div
      className={cn(
        "card border-l-4 transition-all duration-200 animate-slide-up",
        confidenceBorder
      )}
    >
      {/* Header */}
      <div className="flex items-start justify-between p-4">
        <div className="flex items-start gap-3">
          <div
            className={cn(
              "mt-0.5 rounded-lg p-2",
              alert.confidence_level === "high"
                ? "bg-red-50"
                : alert.confidence_level === "medium"
                ? "bg-yellow-50"
                : "bg-green-50"
            )}
          >
            <AlertTriangle
              className={cn(
                "h-5 w-5",
                alert.confidence_level === "high"
                  ? "text-red-600"
                  : alert.confidence_level === "medium"
                  ? "text-yellow-600"
                  : "text-green-600"
              )}
            />
          </div>
          <div>
            <p className="text-sm font-medium text-gray-900">
              {alert.spike_summary}
            </p>
            <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-gray-500">
              <span className={cn("font-medium", confidence.color)}>
                {confidence.label}
              </span>
              <span className="flex items-center gap-1">
                <TrendingUp className="h-3.5 w-3.5" />
                {formatPct(alert.expected_occupancy_lift_pct)} lift
              </span>
              <span className="flex items-center gap-1">
                <Clock className="h-3.5 w-3.5" />
                {alert.timing_window.lead_time_days} days lead time
              </span>
            </div>
          </div>
        </div>

        <div className="flex items-center gap-2">
          {onAcknowledge && (
            <button
              onClick={onAcknowledge}
              className="rounded-lg px-3 py-1.5 text-xs font-medium text-brand-600 hover:bg-brand-50 transition-colors"
            >
              <CheckCircle2 className="h-4 w-4" />
            </button>
          )}
          <button
            onClick={() => setExpanded(!expanded)}
            className="rounded-lg p-1.5 text-gray-400 hover:bg-gray-100 transition-colors"
          >
            {expanded ? (
              <ChevronUp className="h-4 w-4" />
            ) : (
              <ChevronDown className="h-4 w-4" />
            )}
          </button>
        </div>
      </div>

      {/* Expanded Details */}
      {expanded && (
        <div className="border-t border-gray-100 px-4 py-4 space-y-4 animate-fade-in">
          {/* Cause breakdown */}
          {alert.cause_breakdown.length > 0 && (
            <div>
              <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-500 mb-2">
                Trigger Signals
              </h4>
              <div className="space-y-2">
                {alert.cause_breakdown.map((cause, i) => (
                  <div
                    key={i}
                    className="flex items-center justify-between rounded-lg bg-gray-50 px-3 py-2"
                  >
                    <div className="flex items-center gap-2">
                      <Target className="h-4 w-4 text-brand-500" />
                      <span className="text-sm text-gray-700">
                        {cause.signal_name}
                      </span>
                    </div>
                    <span className="text-xs font-medium text-gray-500">
                      {cause.weight}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Timing */}
          <div className="grid grid-cols-3 gap-4">
            <div>
              <p className="text-xs text-gray-500">Start</p>
              <p className="text-sm font-medium text-gray-900">
                {formatDate(alert.timing_window.start)}
              </p>
            </div>
            <div>
              <p className="text-xs text-gray-500">Peak</p>
              <p className="text-sm font-medium text-gray-900">
                {formatDate(alert.timing_window.peak)}
              </p>
            </div>
            <div>
              <p className="text-xs text-gray-500">End</p>
              <p className="text-sm font-medium text-gray-900">
                {formatDate(alert.timing_window.end)}
              </p>
            </div>
          </div>

          {/* Explanation */}
          {alert.explanation && (
            <div className="rounded-lg bg-brand-50 p-3">
              <p className="text-sm text-brand-800">{alert.explanation}</p>
            </div>
          )}

          {/* Recommended Actions */}
          <div>
            <h4 className="text-xs font-semibold uppercase tracking-wider text-gray-500 mb-2">
              Recommended Actions
            </h4>
            <div className="space-y-2">
              {alert.recommended_actions.map((action, i) => (
                <div
                  key={i}
                  className="rounded-lg border border-gray-200 px-3 py-2"
                >
                  <div className="flex items-center gap-2">
                    <span
                      className={cn(
                        "badge",
                        action.category === "pricing"
                          ? "badge-high"
                          : action.category === "staffing"
                          ? "badge-medium"
                          : "badge-low"
                      )}
                    >
                      {action.category}
                    </span>
                    <span className="text-sm text-gray-700">
                      {action.action_text}
                    </span>
                  </div>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
