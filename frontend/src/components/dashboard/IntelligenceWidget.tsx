"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { CityIntelligence } from "@/types";
import { api } from "@/lib/api-client";
import { cn } from "@/lib/utils";
import { useWebSocket } from "@/lib/websocket-context";
import { useAnimatedValue } from "@/lib/hooks/useAnimatedValue";
import { AnimatedScoreRing } from "@/components/dashboard/AnimatedScoreRing";
import {
  TrendingUp,
  MapPin,
  ArrowUpRight,
  ArrowDownRight,
  Minus,
  BrainCircuit,
  ChevronRight,
  Radio,
  AlertCircle,
  DollarSign,
} from "lucide-react";
import Link from "next/link";

const severityConfig: Record<string, { border: string; bg: string; text: string; dot: string; label: string }> = {
  critical: { border: "border-l-red-500", bg: "bg-red-50", text: "text-red-700", dot: "bg-red-500", label: "Critical" },
  high:     { border: "border-l-orange-400", bg: "bg-orange-50", text: "text-orange-700", dot: "bg-orange-400", label: "High" },
  medium:   { border: "border-l-amber-400", bg: "bg-amber-50", text: "text-amber-700", dot: "bg-amber-400", label: "Medium" },
  low:      { border: "border-l-green-500", bg: "bg-green-50", text: "text-green-700", dot: "bg-green-500", label: "Low" },
};

const trendIcon: Record<string, any> = {
  rising: ArrowUpRight,
  stable: Minus,
  declining: ArrowDownRight,
};

const trendColor: Record<string, string> = {
  rising: "text-green-600",
  stable: "text-gray-400",
  declining: "text-red-500",
};

// ── Sub-component for individual city rows ──────────────────────────────
// Extracted so useAnimatedValue is always called at the top level,
// respecting React's Rules of Hooks.

function IntelligenceCityRow({ city }: { city: CityIntelligence }) {
  const animatedScore = useAnimatedValue(city.demand_score, 700);

  const cfg = severityConfig[city.severity] || severityConfig.low;
  const TrendIcon = trendIcon[city.trend] || Minus;
  const tColor = trendColor[city.trend] || "text-gray-400";

  const scoreColor =
    city.severity === "critical" ? "#ef4444" :
    city.severity === "high" ? "#f97316" :
    city.severity === "medium" ? "#f59e0b" : "#22c55e";

  return (
    <Link
      key={city.city}
      href={`/intelligence?city=${encodeURIComponent(city.city)}`}
      className={cn(
        "block rounded-xl border border-gray-100 border-l-4 p-4 hover:shadow-md transition-all duration-200",
        cfg.border,
        cfg.bg
      )}
    >
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0 flex-1">
          <div className="flex items-center gap-2 mb-1">
            <MapPin className="h-3.5 w-3.5 text-gray-400" />
            <span className="text-sm font-semibold text-gray-900">{city.city}</span>
            <span className={cn("inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px] font-bold", cfg.bg, cfg.text)}>
              <span className={cn("h-1.5 w-1.5 rounded-full", cfg.dot)} />
              {cfg.label}
            </span>
          </div>

          {/* Animated score bar */}
          <div className="flex items-center gap-2 mt-2">
            <div className="flex-1 h-2 rounded-full bg-gray-100 overflow-hidden">
              <div
                className="h-full rounded-full"
                style={{
                  width: `${Math.round(animatedScore)}%`,
                  backgroundColor: scoreColor,
                }}
              />
            </div>
            <span className="text-lg font-bold text-gray-900 w-8 text-right tabular-nums">
              {Math.round(animatedScore)}
            </span>
          </div>

          {/* Stats row */}
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 mt-2 text-[11px] text-gray-500">
            <span className="flex items-center gap-1">
              <Radio className="h-3 w-3" />
              {city.signal_count} signals
            </span>
            <span className="flex items-center gap-1">
              <TrendIcon className={cn("h-3 w-3", tColor)} />
              {city.trend}
            </span>
            {city.anomaly.has_anomaly && (
              <span className="flex items-center gap-1 text-red-500 font-semibold">
                <AlertCircle className="h-3 w-3" />
                Anomaly
              </span>
            )}
            {city.revenue_impact && (
              <span className="flex items-center gap-1">
                <DollarSign className="h-3 w-3 text-green-500" />
                ₹{(city.revenue_impact.total_revenue_impact_inr / 1000).toFixed(0)}K
              </span>
            )}
          </div>
        </div>

        {/* Animated score ring */}
        <AnimatedScoreRing
          score={city.demand_score}
          color={scoreColor}
          size={14}
          strokeWidth={3}
          duration={700}
        />
      </div>
    </Link>
  );
}

export function IntelligenceWidget() {
  const [cities, setCities] = useState<CityIntelligence[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [isUpdating, setIsUpdating] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  const loadTopCities = useCallback(async () => {
    try {
      const data = await api.intelligence.heatmap({ min_signals: 1 });
      setCities((data.cities || []).slice(0, 5));
      setError(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load intelligence");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadTopCities();
  }, [loadTopCities]);

  // ── WebSocket live refresh ───────────────────────────────────────
  const { subscribe } = useWebSocket();

  useEffect(() => {
    return subscribe((msg) => {
      if (msg.type !== "signals:new" || !Array.isArray(msg.data)) return;
      if (msg.data.length === 0) return;

      // Debounce: re-fetch 2s after last signal batch
      if (debounceRef.current) clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(async () => {
        setIsUpdating(true);
        await loadTopCities();
        setIsUpdating(false);
      }, 2000);
    });
  }, [subscribe, loadTopCities]);

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  if (loading) {
    return (
      <div className="card p-5">
        <div className="flex items-center gap-2 mb-4">
          <BrainCircuit className="h-5 w-5 text-brand-600" />
          <h3 className="text-base font-semibold text-gray-900">Demand Intelligence</h3>
        </div>
        <div className="space-y-3">
          {[...Array(3)].map((_, i) => (
            <div key={i} className="h-16 rounded-lg shimmer" />
          ))}
        </div>
      </div>
    );
  }

  if (error || cities.length === 0) {
    return (
      <div className="card p-5">
        <div className="flex items-center gap-2 mb-4">
          <BrainCircuit className="h-5 w-5 text-brand-600" />
          <h3 className="text-base font-semibold text-gray-900">Demand Intelligence</h3>
          <span className="badge badge-info ml-auto">Live</span>
        </div>
        <div className="py-8 text-center text-sm text-gray-400">
          <BrainCircuit className="h-10 w-10 mx-auto mb-3 text-gray-200" />
          <p className="font-medium text-gray-500">No intelligence data yet</p>
          <p className="text-xs mt-1">Poll signal sources to generate city demand scores</p>
        </div>
      </div>
    );
  }

  return (
    <div className={cn("card p-5 transition-all duration-300", isUpdating && "ring-1 ring-brand-300/50 animate-pulse-dot")}>
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-2">
          <div className="relative">
            <BrainCircuit className={cn("h-5 w-5", isUpdating ? "text-brand-600" : "text-brand-600")} />
            {isUpdating && (
              <span className="absolute -top-0.5 -right-0.5 h-2 w-2 rounded-full bg-brand-400 animate-ping" />
            )}
          </div>
          <h3 className="text-base font-semibold text-gray-900 flex items-center gap-2">
            Demand Intelligence
            {isUpdating && (
              <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-1.5 py-0.5 text-[9px] font-semibold text-brand-600 border border-brand-200 animate-fade-in">
                Updating
              </span>
            )}
          </h3>
        </div>
        <Link
          href="/intelligence"
          className="flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700"
        >
          View All <ChevronRight className="h-3.5 w-3.5" />
        </Link>
      </div>

      <div className="space-y-2.5">
        {cities.map((city, idx) => (
          <div key={city.city} className={`animate-slide-up-sm stagger-${idx + 1}`}>
            <IntelligenceCityRow city={city} />
          </div>
        ))}
      </div>
    </div>
  );
}
