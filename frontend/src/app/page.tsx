"use client";

import { useState, useEffect, useRef } from "react";
import { AlertCard } from "@/components/dashboard/AlertCard";
import { ForecastTimeline } from "@/components/dashboard/ForecastTimeline";
import { SignalFeed } from "@/components/dashboard/SignalFeed";
import { ActionPanel } from "@/components/dashboard/ActionPanel";
import { api } from "@/lib/api-client";
import { TimeseriesPoint } from "@/types";
import {
  TrendingUp,
  Radio,
  ArrowUpRight,
  ArrowDownRight,
  Minus,
  ChevronRight,
  Sparkles,
  CalendarDays,
  Crosshair,
  MapPin,
} from "lucide-react";
import { IntelligenceWidget } from "@/components/dashboard/IntelligenceWidget";
import { BookingInsights } from "@/components/dashboard/BookingInsights";
import { useToast } from "@/lib/toast-context";
import { useWebSocket } from "@/lib/websocket-context";
import { sortSignalsByLatest } from "@/lib/utils";
import { AnimatedCounter } from "@/components/ui/AnimatedCounter";

export default function DashboardPage() {
  const [overview, setOverview] = useState<any>(null);
  const [forecasts, setForecasts] = useState<any[]>([]);
  const [signals, setSignals] = useState<any[]>([]);
  const [forecastData, setForecastData] = useState<TimeseriesPoint[]>([]);
  const [forecastActions, setForecastActions] = useState<any[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [signalSummary, setSignalSummary] = useState<any>(null);
  const { addToast } = useToast();

  async function loadDashboard() {
    setLoading(true);
    try {
      const [overviewData, signalsData, forecastsData, summaryData] = await Promise.all([
        api.analytics.overview().catch(() => null),
        api.signals.list().catch(() => []),
        api.forecasts.list({ is_active: true }).catch(() => ({ items: [] })),
        api.signals.summary().catch(() => null),
      ]);

      setOverview(overviewData);
      setSignalSummary(summaryData);
      setSignals((prev) => {
        const apiIds = new Set((signalsData || []).map((s: any) => s.id));
        const extras = prev.filter((s: any) => !apiIds.has(s.id));
        return sortSignalsByLatest([...(signalsData || []), ...extras]);
      });
      const fcItems = forecastsData?.items || [];
      setForecasts(fcItems);

      // Load actions from the first active forecast
      if (fcItems.length > 0) {
        try {
          const detail = await api.forecasts.get(fcItems[0].id);
          setForecastActions(detail?.actions || []);
        } catch {
          // ignore
        }
      }
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadDashboard();
  }, []);

  // ── Live WebSocket subscriptions ──────────────────────────────────

  const { isConnected, subscribe } = useWebSocket();
  const [newSignalIds, setNewSignalIds] = useState<Set<string>>(new Set());
  const highlightTimersRef = useRef<ReturnType<typeof setTimeout>[]>([]);

  useEffect(() => {
    const unsub = subscribe((msg) => {
      // Ingest live signals as they arrive
      if (msg.type === "signals:new" && Array.isArray(msg.data)) {
        const newSignals = msg.data as any[];
        setSignals((prev) => {
          const existingIds = new Set(prev.map((s) => s.id));
          const fresh = newSignals.filter((s) => !existingIds.has(s.id));
          if (fresh.length === 0) return prev;

          // Track IDs for the 5 s highlight animation
          setNewSignalIds((prevIds) => {
            const next = new Set(prevIds);
            fresh.forEach((s) => next.add(s.id));
            const timer = setTimeout(() => {
              setNewSignalIds((current) => {
                const cleaned = new Set(current);
                fresh.forEach((s) => cleaned.delete(s.id));
                return cleaned;
              });
            }, 5000);
            highlightTimersRef.current.push(timer);
            return next;
          });

          return sortSignalsByLatest([...fresh, ...prev]);
        });
      }

      // Toast on new alerts
      if (msg.type === "alerts:new" && Array.isArray(msg.data) && msg.data.length > 0) {
        addToast({
          title: `New Alert${msg.data.length > 1 ? "s" : ""}`,
          description: `${msg.data.length} demand surge alert${msg.data.length > 1 ? "s" : ""} just arrived`,
          variant: "warning",
        });
      }
    });

    return () => {
      unsub();
      highlightTimersRef.current.forEach(clearTimeout);
      highlightTimersRef.current = [];
    };
  }, [subscribe, addToast]);

  async function handleGenerateForecast() {
    addToast({ title: "No properties configured", description: "Add a property via the backend API to enable forecast generation", variant: "info" });
  }

  if (loading) {
    return (
      <div className="space-y-6 animate-fade-in">
        <div className="card overflow-hidden">
          <div className="h-40 bg-gradient-to-r from-brand-100 via-brand-200/50 to-brand-100 shimmer" />
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 p-6">
            {[...Array(4)].map((_, i) => (
              <div key={i} className="h-20 rounded-lg shimmer" />
            ))}
          </div>
        </div>
      </div>
    );
  }

  const activeForecasts = overview?.active_forecasts ?? 0;
  const activeSignals = overview?.active_signals ?? 0;
  const hasData = activeForecasts > 0 || activeSignals > 0 || signals.length > 0;

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Hero Banner */}
      <div className="card overflow-hidden animate-slide-up">
        <div className="relative overflow-hidden px-6 py-7 bg-gradient-to-br from-brand-800 via-brand-700 to-pulse-600">
          {/* Aurora background overlay */}
          <div className="absolute inset-0 bg-aurora opacity-30" />
          <div className="absolute inset-0 opacity-15">
            <div className="absolute top-0 right-0 w-96 h-96 rounded-full bg-white blur-3xl -translate-y-1/2 translate-x-1/4 animate-aurora" style={{animationDelay: '0s'}} />
            <div className="absolute bottom-0 left-1/4 w-64 h-64 rounded-full bg-pulse-300 blur-3xl translate-y-1/2 animate-aurora-slow" style={{animationDelay: '1s'}} />
            <div className="absolute top-1/3 right-1/4 w-48 h-48 rounded-full bg-brand-400 blur-3xl animate-aurora" style={{animationDelay: '2s'}} />
          </div>
          <div className="relative z-10 flex items-start justify-between">
            <div className="animate-slide-up-sm">
              <div className="flex items-center gap-2 mb-2">
                <Sparkles className="h-4 w-4 text-pulse-300" />
                <span className="text-xs font-semibold text-pulse-200 uppercase tracking-widest">AI-Powered Platform</span>
                <span className={`flex items-center gap-1.5 rounded-full px-2 py-0.5 text-[10px] font-medium ${
                  isConnected ? "bg-green-500/20 text-green-200 animate-glow-pulse" : "bg-red-500/20 text-red-200"
                }`}>
                  <span className={`h-1.5 w-1.5 rounded-full ${isConnected ? "bg-green-400 animate-pulse" : "bg-red-400"}`} />
                  {isConnected ? "Live" : "Offline"}
                </span>
              </div>
              <h1 className="text-2xl font-bold text-white flex items-center gap-3">
                <span className="text-glow">Welcome to HotelPulse</span>
                <span className="h-5 w-[2px] bg-brand-300 animate-typewriter-cursor" />
              </h1>
              <p className="mt-1.5 text-brand-200 max-w-xl text-sm leading-relaxed">
                Forecast booking surges before they happen. Monitor demand signals,
                get actionable alerts, and prepare your property for peak periods.
              </p>
              {overview?.summary && (
                <p className="mt-2 text-xs text-pulse-200 opacity-80">{overview.summary}</p>
              )}
            </div>
            {hasData && (
              <a
                href="/forecasts"
                className="flex items-center gap-2 px-4 py-2 bg-white/20 hover:bg-white/30 text-white rounded-lg text-sm font-medium transition-all duration-200 hover:shadow-lg mt-1 active:scale-95"
              >
                <TrendingUp className="h-3.5 w-3.5" />
                View Forecasts
              </a>
            )}
          </div>
        </div>

        {/* Quick Stats */}
        <div className="grid grid-cols-2 gap-0 sm:grid-cols-3 divide-x divide-y sm:divide-y-0 divide-gray-100">
          <QuickStat
            icon={TrendingUp}
            label="Active Forecasts"
            value={String(activeForecasts)}
            subtext={activeForecasts > 0 ? "AI-generated" : "Generate one"}
            trend={activeForecasts > 0 ? "up" : "neutral"}
            iconColor="text-green-600"
            iconBg="bg-green-50"
            index={0}
          />
          <QuickStat
            icon={Radio}
            label="Signals Tracked"
            value={String(activeSignals)}
            subtext={activeSignals > 0 ? "In database" : "Poll sources"}
            trend={activeSignals > 0 ? "up" : "neutral"}
            iconColor="text-pulse-600"
            iconBg="bg-pulse-50"
            index={1}
          />
          <QuickStat
            icon={MapPin}
            label="Cities Monitored"
            value={String(new Set(signals.map((s: any) => s.city).filter(Boolean)).size)}
            subtext="Unique cities with demand signals"
            trend="neutral"
            iconColor="text-emerald-600"
            iconBg="bg-emerald-50"
            index={2}
          />
        </div>
      </div>

      {/* Signal Stats */}
      {signals.length > 0 && (
        <div className="grid grid-cols-2 sm:grid-cols-4 gap-4 animate-slide-up">
          <SignalStat
            icon={Radio}
            label="Total Signals"
            value={String(signals.length)}
            subtext={`Filtered from ${signalSummary?.total_signals ?? signals.length}`}
            iconColor="text-brand-600"
            iconBg="bg-brand-50/80"
            borderColor="border-brand-100"
            index={0}
          />
          <SignalStat
            icon={CalendarDays}
            label="Today"
            value={String(signals.filter((s: any) => {
              const d = new Date(s.detected_at);
              const now = new Date();
              return d.toDateString() === now.toDateString();
            }).length)}
            subtext="New signals detected today"
            iconColor="text-blue-600"
            iconBg="bg-blue-50/80"
            borderColor="border-blue-100"
            index={1}
          />
          <SignalStat
            icon={Crosshair}
            label="High Impact"
            value={String(signals.filter((s: any) => (s.expected_impact_pct ?? 0) >= 15).length)}
            subtext="Signals ≥ 15% occupancy lift"
            iconColor="text-red-500"
            iconBg="bg-red-50/80"
            borderColor="border-red-100"
            index={2}
          />
          <SignalStat
            icon={MapPin}
            label="Cities"
            value={String(new Set(signals.map((s: any) => s.city).filter(Boolean)).size)}
            subtext="Unique cities tracked"
            iconColor="text-emerald-600"
            iconBg="bg-emerald-50/80"
            borderColor="border-emerald-100"
            index={3}
          />
        </div>
      )}

      {/* Main Dashboard Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3 animate-fade-in">
        {/* Left Column */}
        <div className="lg:col-span-2 space-y-6">
          {/* Forecast Timeline */}
          <div className="card p-6 stagger-1 animate-slide-up-sm">
            <div className="flex items-center justify-between mb-5">
              <div>
                <h3 className="text-base font-semibold text-gray-900">30-Day Occupancy Forecast</h3>
                <p className="text-xs text-gray-400 mt-0.5">
                  AI-powered occupancy prediction based on demand signals
                </p>
              </div>
            </div>
            <ForecastTimeline
              data={forecastData.length > 0 ? forecastData : generateFallbackData()}
              baseline={62}
            />
          </div>

          {/* Surge Alerts */}
          <div className="card p-6 stagger-2 animate-slide-up-sm">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-semibold text-gray-900">Demand Surge Alerts</h3>
                <p className="text-xs text-gray-400 mt-0.5">
                  {forecasts.length > 0 ? `${forecasts.length} active forecast${forecasts.length > 1 ? "s" : ""}` : "No forecasts yet"}
                </p>
              </div>
              <a href="/forecasts" className="flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700">
                View all <ChevronRight className="h-3.5 w-3.5" />
              </a>
            </div>
            <div className="space-y-3">
              {forecasts.length > 0 ? (
                forecasts.slice(0, 3).map((fc: any) => (
                  <AlertCard
                    key={fc.id}
                    alert={{
                      spike_summary: fc.spike_summary,
                      confidence_level: fc.confidence_level,
                      confidence_pct: fc.confidence_pct,
                      confidence_reason: `${fc.confidence_pct}% confidence — ML-generated`,
                      timing_window: {
                        start: fc.predicted_start,
                        peak: fc.predicted_peak || fc.predicted_start,
                        end: fc.predicted_end,
                        lead_time_days: fc.lead_time_days,
                      },
                      expected_occupancy_lift_pct: fc.expected_occupancy_lift_pct,
                      expected_occupancy_peak_pct: fc.expected_occupancy_peak_pct,
                      baseline_occupancy_pct: fc.baseline_occupancy_pct,
                      cause_breakdown: fc.forecast_metadata?.cause_breakdown || [],
                      recommended_actions: forecastActions
                        .filter((a) => true)
                        .slice(0, 3)
                        .map((a) => ({ category: a.category, action_text: a.action_text, priority: a.priority })),
                      explanation: fc.explanation || "",
                    }}
                  />
                ))
              ) : (
                <div className="text-center py-10 text-sm text-gray-400">
                  <TrendingUp className="h-10 w-10 mx-auto mb-3 text-gray-200" />
                  <p className="font-medium text-gray-500">No forecasts yet</p>
                  <p className="text-xs mt-1">Poll signal sources and generate a forecast to see predictions</p>
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Right Column */}
        <div className="space-y-6">
          {/* Booking Predictions */}
          <div className="stagger-3 animate-slide-up-sm"><BookingInsights /></div>

          {/* Demand Intelligence Widget */}
          <div className="stagger-4 animate-slide-up-sm"><IntelligenceWidget /></div>

          {/* Signal Feed */}
          <div className="card p-5 stagger-5 animate-slide-up-sm">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-semibold text-gray-900">Signal Feed</h3>
                <p className="text-xs text-gray-400 mt-0.5">{signals.length} signals in DB</p>
              </div>
              <a href="/signals" className="text-xs font-medium text-brand-600 hover:text-brand-700 flex items-center gap-1">
                Manage <ChevronRight className="h-3.5 w-3.5" />
              </a>
            </div>
            <SignalFeed signals={signals.slice(0, 8)} newSignalIds={newSignalIds} />
          </div>

          {/* Pending Actions */}
          <div className="card p-5 stagger-6 animate-slide-up-sm">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-semibold text-gray-900">Pending Actions</h3>
              {forecastActions.length > 0 ? (
                <span className="badge badge-warning">{forecastActions.filter((a) => !a.is_completed).length} open</span>
              ) : (
                <span className="badge badge-info">No data</span>
              )}
            </div>
            <ActionPanel
              actions={
                forecastActions.length > 0
                  ? forecastActions.map((a) => ({
                      category: a.category,
                      action_text: a.action_text,
                      priority: a.priority,
                    }))
                  : []
              }
            />
          </div>
        </div>
      </div>

      {/* Getting Started (show only when no data) */}
      {!hasData && (
        <div className="card p-6 animate-slide-up">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-semibold text-gray-900">Get Started in 3 Steps</h3>
            <span className="badge badge-info">Setup Guide</span>
          </div>
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <StepCard step={1} title="Poll Signal Sources" description="Fetch demand signals from sports, festivals, news, weather, and social media." action="Poll Signals" href="/signals" color="from-pulse-500 to-pulse-600" />
            <StepCard step={2} title="Generate Forecasts" description="Run the ML pipeline to generate occupancy predictions and surge alerts." action="View Forecasts" href="/forecasts" color="from-purple-500 to-purple-600" />
            <StepCard step={3} title="Monitor Signals" description="Track real-time demand signals and get alerted to booking surges." action="View Signals" href="/signals" color="from-brand-500 to-brand-600" />
          </div>
        </div>
      )}
    </div>
  );
}

function generateFallbackData(): TimeseriesPoint[] {
  const today = new Date();
  return Array.from({ length: 30 }, (_, i) => {
    const date = new Date(today);
    date.setDate(today.getDate() + i);
    const base = 60 + Math.sin(i * 0.4) * 6;
    const surge = i >= 10 && i <= 16 ? 20 + Math.sin((i - 10) * 0.9) * 8 : 0;
    const occ = Math.min(98, Math.max(30, base + surge));
    return { date: date.toISOString(), predicted_occupancy: occ, lower_bound: Math.max(0, occ - 7), upper_bound: Math.min(100, occ + 7) };
  });
}

function QuickStat({ icon: Icon, label, value, subtext, trend, iconColor, iconBg, index = 0 }: {
  icon: any; label: string; value: string; subtext: string;
  trend: "up" | "down" | "neutral"; iconColor: string; iconBg: string; index?: number;
}) {
  const TrendIcon = trend === "up" ? ArrowUpRight : trend === "down" ? ArrowDownRight : Minus;
  const trendColor = trend === "up" ? "text-green-500" : trend === "down" ? "text-red-500" : "text-gray-400";

  return (
    <div className={`flex items-center gap-4 p-5 hover:bg-gray-50 hover:shadow-inner hover:border-brand-100 transition-all duration-200 cursor-default stagger-${index + 1} animate-slide-up-sm card-shine`}>
      <div className={`rounded-xl ${iconBg} p-3 flex-shrink-0 transition-all duration-200`}>
        <Icon className={`h-5 w-5 ${iconColor}`} />
      </div>
      <div className="min-w-0">
        <p className="text-xs font-medium text-gray-500">{label}</p>
        <div className="flex items-center gap-1.5">
          <p className="text-2xl font-bold text-gray-900 leading-tight tabular-nums animate-count-up">
            <AnimatedCounter value={Number(value)} duration={1000} />
          </p>
          <TrendIcon className={`h-4 w-4 ${trendColor}`} />
        </div>
        <p className="text-[11px] text-gray-400 truncate">{subtext}</p>
      </div>
    </div>
  );
}

function StepCard({ step, title, description, action, href, color }: {
  step: number; title: string; description: string; action: string; href: string; color: string;
}) {
  return (
    <a href={href} className={`group relative rounded-xl border border-gray-200 p-5 hover:border-gray-300 hover:shadow-lg hover:-translate-y-0.5 transition-all duration-200 overflow-hidden stagger-${step} animate-slide-up-sm`}>
      <div className="absolute top-0 right-0 w-24 h-24 rounded-full bg-gradient-to-br opacity-5 group-hover:opacity-10 transition-opacity -translate-y-8 translate-x-8" />
      <div className={`flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br ${color} text-sm font-bold text-white mb-3 shadow-sm group-hover:shadow-md group-hover:scale-110 transition-all duration-200`}>
        {step}
      </div>
      <h4 className="font-semibold text-gray-900 group-hover:text-brand-700 transition-colors text-sm">{title}</h4>
      <p className="mt-1 text-xs text-gray-500 leading-relaxed">{description}</p>
      <span className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-brand-600 group-hover:text-brand-700 transition-colors">
        {action} <ChevronRight className="h-3.5 w-3.5 group-hover:translate-x-0.5 transition-transform" />
      </span>
    </a>
  );
}

function SignalStat({ icon: Icon, label, value, subtext, iconColor, iconBg, borderColor, index = 0 }: {
  icon: any; label: string; value: string; subtext: string;
  iconColor: string; iconBg: string; borderColor: string; index?: number;
}) {
  return (
    <div className={`rounded-xl border ${borderColor} ${iconBg}/30 p-4 hover:shadow-md hover:-translate-y-0.5 transition-all duration-200 cursor-default stagger-${index + 1} animate-slide-up-sm card-shine`}>
      <div className="flex items-start justify-between mb-3">
        <div className={`rounded-lg ${iconBg} p-2.5`}>
          <Icon className={`h-4.5 w-4.5 ${iconColor}`} />
        </div>
        <span className={`text-[10px] font-semibold uppercase tracking-wider ${iconColor} opacity-60`}>
          {label}
        </span>
      </div>
      <div className="flex items-baseline gap-1.5">          <span className="text-2xl font-bold text-gray-900 leading-tight tabular-nums animate-count-up">
            <AnimatedCounter value={Number(value)} duration={1000} />
          </span>
      </div>
      <p className="mt-0.5 text-[11px] text-gray-400 leading-tight">{subtext}</p>
    </div>
  );
}
