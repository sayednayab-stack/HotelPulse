"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { BookingInsight, BookingPrediction } from "@/types";
import { api } from "@/lib/api-client";
import { cn, formatDate } from "@/lib/utils";
import { useWebSocket } from "@/lib/websocket-context";
import {
  CalendarCheck,
  TrendingUp,
  DollarSign,
  Users,
  Building2,
  BarChart3,
  RefreshCw,
  Sparkles,
  Hotel,
} from "lucide-react";

// ── Metric Card ───────────────────────────────────────────────────────

function MetricCard({
  icon: Icon,
  label,
  value,
  sublabel,
  color,
}: {
  icon: any;
  label: string;
  value: string;
  sublabel?: string;
  color: string;
}) {
  return (
    <div className="rounded-lg bg-gray-50 p-3 text-center">
      <div className="flex items-center justify-center gap-1.5 mb-1">
        <Icon className={`h-3.5 w-3.5 ${color}`} />
        <span className="text-[10px] font-semibold text-gray-400 uppercase tracking-wide">{label}</span>
      </div>
      <p className={`text-lg font-bold ${color} mt-0.5`}>{value}</p>
      {sublabel && <p className="text-[10px] text-gray-400 mt-0.5">{sublabel}</p>}
    </div>
  );
}

// ── Booking Day Row ───────────────────────────────────────────────────

function BookingDayRow({ prediction, index }: { prediction: BookingPrediction; index: number }) {
  const barWidth = Math.max(8, Math.round(prediction.occupancy_pct * 0.8));
  const isPeak = prediction.occupancy_pct >= 80;
  const dateObj = new Date(prediction.date);
  const dayName = dateObj.toLocaleDateString("en-IN", { weekday: "short" });
  const dateStr = dateObj.toLocaleDateString("en-IN", { day: "numeric", month: "short" });

  return (
    <div className={cn(
      "flex items-center gap-3 px-3 py-1.5 rounded-lg transition-colors",
      isPeak ? "bg-brand-50" : "hover:bg-gray-50"
    )}>
      <span className="w-20 text-[11px] font-medium text-gray-500 shrink-0">
        {dayName}, {dateStr}
      </span>
      <div className="flex-1 flex items-center gap-2">
        <div className="flex-1 h-2 rounded-full bg-gray-100 overflow-hidden">
          <div
            className={cn(
              "h-full rounded-full transition-all duration-500",
              isPeak ? "bg-brand-500" : "bg-brand-300"
            )}
            style={{ width: `${barWidth}%` }}
          />
        </div>
        <span className={cn(
          "text-xs font-semibold w-8 text-right tabular-nums",
          isPeak ? "text-brand-700" : "text-gray-600"
        )}>
          {prediction.occupancy_pct}%
        </span>
      </div>
      <span className="w-16 text-[11px] text-gray-400 text-right tabular-nums shrink-0">
        ₹{(prediction.avg_rate / 1000).toFixed(1)}K
      </span>
      <span className="w-12 text-[11px] text-gray-400 text-right tabular-nums shrink-0">
        {prediction.predicted_bookings}
      </span>
    </div>
  );
}

// ── Main Widget ────────────────────────────────────────────────────────

export function BookingInsights() {
  const [insight, setInsight] = useState<BookingInsight | null>(null);
  const [loading, setLoading] = useState(true);
  const [showAll, setShowAll] = useState(false);
  const [isUpdating, setIsUpdating] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const loadInsight = useCallback(async () => {
    try {
      const data = await api.bookings.insights({ days_ahead: 30 });
      setInsight(data);
    } catch (err) {
      console.warn("Booking insights unavailable:", err);
      setInsight(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadInsight();
  }, [loadInsight]);

  // ── WebSocket live refresh ───────────────────────────────────────
  const { subscribe } = useWebSocket();

  useEffect(() => {
    return subscribe((msg) => {
      if (msg.type !== "signals:new" || !Array.isArray(msg.data)) return;
      if (msg.data.length === 0) return;

      if (debounceRef.current) clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(async () => {
        setIsUpdating(true);
        await loadInsight();
        setIsUpdating(false);
      }, 2000);
    });
  }, [subscribe, loadInsight]);

  useEffect(() => {
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  if (loading) {
    return (
      <div className="card p-5">
        <div className="flex items-center gap-2 mb-4">
          <CalendarCheck className="h-5 w-5 text-brand-600" />
          <h3 className="text-base font-semibold text-gray-900">Booking Predictions</h3>
        </div>
        <div className="space-y-3">
          {[...Array(4)].map((_, i) => (
            <div key={i} className="h-10 rounded-lg shimmer" />
          ))}
        </div>
      </div>
    );
  }

  if (!insight) {
    return (
      <div className="card p-5">
        <div className="flex items-center gap-2 mb-4">
          <CalendarCheck className="h-5 w-5 text-brand-600" />
          <h3 className="text-base font-semibold text-gray-900">Booking Predictions</h3>
        </div>
        <div className="py-8 text-center text-sm text-gray-400">
          <Hotel className="h-10 w-10 mx-auto mb-3 text-gray-200" />
          <p className="font-medium text-gray-500">No booking data yet</p>
          <p className="text-xs mt-1">Add properties with booking history to see predictions</p>
        </div>
      </div>
    );
  }

  const visiblePredictions = showAll ? insight.predictions : insight.predictions.slice(0, 7);

  return (
    <div className={cn(
      "card p-5 transition-all duration-300",
      isUpdating && "ring-1 ring-brand-300/50"
    )}>
      {/* Header */}
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <div className="relative">
            <CalendarCheck className={`h-5 w-5 ${isUpdating ? "text-brand-600" : "text-brand-600"} transition-all duration-300`} />
            {isUpdating && (
              <span className="absolute -top-0.5 -right-0.5 h-2 w-2 rounded-full bg-brand-400 animate-ping" />
            )}
          </div>
          <div>
            <h3 className="text-base font-semibold text-gray-900 flex items-center gap-2">
              Booking Predictions
              {isUpdating && (
                <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-1.5 py-0.5 text-[9px] font-semibold text-brand-600 border border-brand-200 animate-fade-in">
                  <RefreshCw className="h-2.5 w-2.5 animate-spin" />
                  Updating
                </span>
              )}
            </h3>
            <p className="text-[10px] text-gray-400 mt-0.5">
              {formatDate(insight.period_start)} – {formatDate(insight.period_end)}
            </p>
          </div>
        </div>
        <button
          onClick={() => { setIsUpdating(true); loadInsight().finally(() => setTimeout(() => setIsUpdating(false), 600)); }}
          className={cn(
            "rounded-lg p-1.5 transition-all duration-200",
            isUpdating ? "text-brand-600 bg-brand-50" : "text-gray-400 hover:text-gray-600 hover:bg-gray-100"
          )}
          aria-label="Refresh"
        >
          <RefreshCw className={cn("h-3.5 w-3.5", isUpdating && "animate-spin")} />
        </button>
      </div>

      {/* Metric Grid */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-2 mb-4">
        <div className="stagger-1 animate-slide-up-sm">
          <MetricCard
            icon={CalendarCheck}
            label="Bookings"
            value={String(insight.total_predicted_bookings)}
            sublabel={`${insight.predictions.length}-day forecast`}
            color="text-brand-600"
          />
        </div>
        <div className="stagger-2 animate-slide-up-sm">
          <MetricCard
            icon={DollarSign}
            label="Revenue"
            value={`₹${(insight.total_predicted_revenue / 100000).toFixed(1)}L`}
            sublabel={`Avg ₹${(insight.predictions.reduce((s, p) => s + p.avg_rate, 0) / insight.predictions.length / 1000).toFixed(0)}K/room`}
            color="text-green-600"
          />
        </div>
        <div className="stagger-3 animate-slide-up-sm">
          <MetricCard
            icon={TrendingUp}
            label="Avg Occupancy"
            value={`${insight.avg_occupancy_pct}%`}
            sublabel={`Peak ${insight.peak_occupancy_pct}%`}
            color="text-pulse-600"
          />
        </div>
        <div className="stagger-4 animate-slide-up-sm">
          <MetricCard
            icon={BarChart3}
            label="RevPAR"
            value={`₹${insight.avg_revpar}`}
            sublabel={`+${insight.signal_driven_lift_pct}% signal-driven`}
            color="text-amber-600"
          />
        </div>
      </div>

      {/* Channel Mix */}
      <div className="grid grid-cols-2 gap-3 mb-4">
        <div className="rounded-lg border border-gray-100 p-3">
          <p className="text-[10px] font-semibold text-gray-400 uppercase tracking-wide mb-2 flex items-center gap-1">
            <Users className="h-3 w-3" />
            Channel Mix
          </p>
          <div className="space-y-1.5">
            {["OTA", "Direct", "Corporate", "Other"].map((ch) => {
              const total = insight.predictions.reduce(
                (s, p) => s + (p.channel_breakdown[ch.toLowerCase() as keyof typeof p.channel_breakdown] || 0), 0
              );
              const pct = Math.round((total / insight.total_predicted_bookings) * 100);
              return (
                <div key={ch} className="flex items-center gap-2">
                  <span className="text-[11px] text-gray-500 w-14">{ch}</span>
                  <div className="flex-1 h-1.5 rounded-full bg-gray-100 overflow-hidden">
                    <div
                      className={cn(
                        "h-full rounded-full",
                        ch === "OTA" ? "bg-blue-400" :
                        ch === "Direct" ? "bg-green-400" :
                        ch === "Corporate" ? "bg-purple-400" : "bg-gray-400"
                      )}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <span className="text-[11px] font-medium text-gray-600 w-8 text-right">{pct}%</span>
                </div>
              );
            })}
          </div>
        </div>

        <div className="rounded-lg border border-gray-100 p-3">
          <p className="text-[10px] font-semibold text-gray-400 uppercase tracking-wide mb-2 flex items-center gap-1">
            <Building2 className="h-3 w-3" />
            Traveler Mix
          </p>
          <div className="space-y-1.5">
            {["Leisure", "Business", "Group"].map((type) => {
              const total = insight.predictions.reduce(
                (s, p) => s + (p.traveler_type_breakdown[type.toLowerCase() as keyof typeof p.traveler_type_breakdown] || 0), 0
              );
              const pct = Math.round((total / insight.total_predicted_bookings) * 100);
              return (
                <div key={type} className="flex items-center gap-2">
                  <span className="text-[11px] text-gray-500 w-14">{type}</span>
                  <div className="flex-1 h-1.5 rounded-full bg-gray-100 overflow-hidden">
                    <div
                      className={cn(
                        "h-full rounded-full",
                        type === "Leisure" ? "bg-amber-400" :
                        type === "Business" ? "bg-indigo-400" : "bg-rose-400"
                      )}
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                  <span className="text-[11px] font-medium text-gray-600 w-8 text-right">{pct}%</span>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Events Driving Demand */}
      {insight.events_in_period.length > 0 && (
        <div className="rounded-lg bg-brand-50 border border-brand-100 p-3 mb-4 animate-slide-up-sm">
          <div className="flex items-center gap-1.5 mb-1.5">
            <Sparkles className="h-3.5 w-3.5 text-brand-600" />
            <p className="text-[10px] font-semibold text-brand-700 uppercase tracking-wide">Signal-Driven Demand</p>
          </div>
          <div className="space-y-1">
            {insight.events_in_period.map((event, i) => (
              <p key={i} className="text-[11px] text-brand-800 flex items-start gap-1.5">
                <span className="text-brand-500 mt-0.5">•</span>
                {event}
              </p>
            ))}
          </div>
        </div>
      )}

      {/* Daily Predictions List */}
      <div className="mb-3 animate-fade-in">
        <div className="flex items-center justify-between mb-1">
          <p className="text-[10px] font-semibold text-gray-400 uppercase tracking-wide">Daily Forecast</p>
          <div className="flex items-center gap-3 text-[10px] text-gray-400">
            <span>Rate</span>
            <span>Rooms</span>
          </div>
        </div>
        <div className="space-y-0.5 max-h-64 overflow-y-auto">
          {visiblePredictions.map((p, i) => (
            <BookingDayRow key={p.date} prediction={p} index={i} />
          ))}
        </div>
      </div>

      {/* Show More / Show Less */}
      {insight.predictions.length > 7 && (
        <button
          onClick={() => setShowAll(!showAll)}
          className="w-full text-center text-[11px] font-medium text-brand-600 hover:text-brand-700 py-1.5 rounded-lg hover:bg-brand-50 transition-colors"
        >
          {showAll ? "Show Less" : `Show All (${insight.predictions.length} days)`}
        </button>
      )}

      {/* Rate Recommendation */}
      <div className="mt-3 rounded-lg bg-gray-50 border border-gray-100 p-3">
        <p className="text-[10px] font-semibold text-gray-400 uppercase tracking-wide mb-1 flex items-center gap-1">
          <DollarSign className="h-3 w-3" />
          Rate Recommendation
        </p>
        <p className="text-xs font-medium text-gray-800">{insight.recommended_rate_adjustment}</p>
      </div>
    </div>
  );
}
