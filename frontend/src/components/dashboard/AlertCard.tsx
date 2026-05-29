"use client";

import { useState } from "react";
import { SurgeAlert } from "@/types";
import { cn, formatDate, formatPct } from "@/lib/utils";
import {
  AlertTriangle,
  TrendingUp,
  Clock,
  ChevronDown,
  ChevronUp,
  CheckCircle2,
  Target,
  Flame,
  CalendarRange,
} from "lucide-react";

interface AlertCardProps {
  alert: SurgeAlert;
  onAcknowledge?: () => void;
}

const confidenceConfig = {
  high: {
    border: "border-l-red-500",
    iconBg: "bg-red-50",
    iconColor: "text-red-600",
    badge: "bg-red-100 text-red-700",
    badgeLabel: "High Confidence",
    barColor: "bg-red-500",
  },
  medium: {
    border: "border-l-amber-400",
    iconBg: "bg-amber-50",
    iconColor: "text-amber-600",
    badge: "bg-amber-100 text-amber-700",
    badgeLabel: "Medium Confidence",
    barColor: "bg-amber-400",
  },
  low: {
    border: "border-l-green-500",
    iconBg: "bg-green-50",
    iconColor: "text-green-600",
    badge: "bg-green-100 text-green-700",
    badgeLabel: "Low Confidence",
    barColor: "bg-green-500",
  },
};

const actionCategoryConfig: Record<string, { label: string; color: string }> = {
  pricing: { label: "Pricing", color: "bg-red-100 text-red-700" },
  staffing: { label: "Staffing", color: "bg-blue-100 text-blue-700" },
  inventory: { label: "Inventory", color: "bg-green-100 text-green-700" },
  supplies: { label: "Supplies", color: "bg-amber-100 text-amber-700" },
  guest_service: { label: "Guest Service", color: "bg-purple-100 text-purple-700" },
};

export function AlertCard({ alert, onAcknowledge }: AlertCardProps) {
  const [expanded, setExpanded] = useState(false);
  const cfg = confidenceConfig[alert.confidence_level] ?? confidenceConfig.low;

  return (
    <div className={cn("card border-l-4 transition-all duration-200 animate-slide-up-sm hover:shadow-md hover:-translate-y-0.5", cfg.border)}>
      {/* Header */}
      <div className="flex items-start justify-between p-4 gap-3">
        <div className="flex items-start gap-3 min-w-0">
          <div className={cn("mt-0.5 rounded-lg p-2 flex-shrink-0", cfg.iconBg)}>
            <Flame className={cn("h-4 w-4", cfg.iconColor)} />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-medium text-gray-900 leading-snug">{alert.spike_summary}</p>

            {/* Meta row */}
            <div className="mt-2 flex flex-wrap items-center gap-2">
              <span className={cn("inline-flex items-center rounded-full px-2 py-0.5 text-[11px] font-semibold", cfg.badge)}>
                {cfg.badgeLabel}
              </span>
              <span className="flex items-center gap-1 text-xs text-gray-500">
                <TrendingUp className="h-3 w-3 text-green-500" />
                +{formatPct(alert.expected_occupancy_lift_pct)} lift
              </span>
              <span className="flex items-center gap-1 text-xs text-gray-500">
                <Clock className="h-3 w-3 text-blue-400" />
                {alert.timing_window.lead_time_days}d lead time
              </span>
            </div>

            {/* Confidence bar */}
            <div className="mt-2.5 flex items-center gap-2">
              <div className="flex-1 h-1.5 rounded-full bg-gray-100 overflow-hidden max-w-[120px]">
                <div
                  className={cn("h-full rounded-full transition-all", cfg.barColor)}
                  style={{ width: `${alert.confidence_pct}%` }}
                />
              </div>
              <span className="text-[11px] font-semibold text-gray-500">{alert.confidence_pct}%</span>
            </div>
          </div>
        </div>

        {/* Actions */}
        <div className="flex items-center gap-1 flex-shrink-0">
          {onAcknowledge && (
            <button
              onClick={onAcknowledge}
              title="Acknowledge"
              className="rounded-lg p-1.5 text-gray-400 hover:text-green-600 hover:bg-green-50 transition-colors"
            >
              <CheckCircle2 className="h-4 w-4" />
            </button>
          )}
            <button
              onClick={() => setExpanded(!expanded)}
              className={cn(
                "rounded-lg p-1.5 transition-all duration-200",
                expanded ? "text-brand-600 bg-brand-50" : "text-gray-400 hover:bg-gray-100"
              )}
            >
            {expanded ? <ChevronUp className="h-4 w-4" /> : <ChevronDown className="h-4 w-4" />}
          </button>
        </div>
      </div>

      {/* Expanded */}
      {expanded && (
        <div className="border-t border-gray-100 px-4 py-4 space-y-4 animate-slide-up-sm">
          {/* Timing strip */}
          <div className="flex items-center gap-1 rounded-xl bg-gray-50 p-3">
            <CalendarRange className="h-4 w-4 text-gray-400 flex-shrink-0 mr-1" />
            <div className="flex flex-1 items-center justify-between text-xs">
              <div className="text-center">
                <p className="text-[10px] text-gray-400 uppercase font-semibold tracking-wide">Start</p>
                <p className="font-semibold text-gray-800 mt-0.5">{formatDate(alert.timing_window.start)}</p>
              </div>
              <div className="flex-1 mx-3 h-px bg-gray-200 relative">
                <span className="absolute left-1/2 -translate-x-1/2 -top-2 text-[10px] text-pulse-500 font-bold">PEAK</span>
                <span className="absolute left-1/2 -translate-x-1/2 top-1 w-2 h-2 rounded-full bg-pulse-500 -translate-y-1.5" />
              </div>
              <div className="text-center">
                <p className="text-[10px] text-gray-400 uppercase font-semibold tracking-wide">Peak</p>
                <p className="font-semibold text-pulse-600 mt-0.5">{formatDate(alert.timing_window.peak)}</p>
              </div>
              <div className="flex-1 mx-3 h-px bg-gray-200" />
              <div className="text-center">
                <p className="text-[10px] text-gray-400 uppercase font-semibold tracking-wide">End</p>
                <p className="font-semibold text-gray-800 mt-0.5">{formatDate(alert.timing_window.end)}</p>
              </div>
            </div>
          </div>

          {/* Cause breakdown */}
          {alert.cause_breakdown?.length > 0 && (
            <div>
              <p className="section-label mb-2">Trigger Signals</p>
              <div className="space-y-2">
                {alert.cause_breakdown.map((cause, i) => (
                  <div key={i} className="flex items-start gap-2.5 rounded-lg bg-gray-50 px-3 py-2.5">
                    <Target className="h-3.5 w-3.5 text-brand-500 flex-shrink-0 mt-0.5" />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-medium text-gray-800">{cause.signal_name}</p>
                        <span className="badge badge-info text-[10px] flex-shrink-0">{cause.weight}</span>
                      </div>
                      {cause.details && (
                        <p className="text-[11px] text-gray-500 mt-0.5">{cause.details}</p>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* AI Explanation */}
          {alert.explanation && (
            <div className="rounded-xl border border-brand-100 bg-brand-50 px-4 py-3">
              <div className="flex items-center gap-1.5 mb-1.5">
                <AlertTriangle className="h-3.5 w-3.5 text-brand-600" />
                <p className="text-[11px] font-semibold text-brand-700 uppercase tracking-wide">AI Analysis</p>
              </div>
              <p className="text-xs text-brand-800 leading-relaxed">{alert.explanation}</p>
            </div>
          )}

          {/* Recommended Actions */}
          {alert.recommended_actions?.length > 0 && (
            <div>
              <p className="section-label mb-2">Recommended Actions</p>
              <div className="space-y-1.5">
                {alert.recommended_actions.map((action, i) => {
                  const cat = actionCategoryConfig[action.category] ?? { label: action.category, color: "bg-gray-100 text-gray-700" };
                  return (
                    <div key={i} className="flex items-center gap-2.5 rounded-lg border border-gray-100 px-3 py-2.5 hover:border-gray-200 transition-colors">
                      <span className="text-xs font-bold text-gray-400 w-4 flex-shrink-0">P{action.priority}</span>
                      <span className={cn("badge text-[10px]", cat.color)}>{cat.label}</span>
                      <span className="text-xs text-gray-700 flex-1">{action.action_text}</span>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
