"use client";

import { useEffect, useState, useCallback, useRef } from "react";
import { CityIntelligence, IntelligenceTrends, TrendPoint } from "@/types";
import { api } from "@/lib/api-client";
import { cn, formatDate } from "@/lib/utils";
import { useWebSocket } from "@/lib/websocket-context";
import { useAnimatedValue } from "@/lib/hooks/useAnimatedValue";
import { AnimatedScoreRing } from "@/components/dashboard/AnimatedScoreRing";import {
  BrainCircuit,
  MapPin,
  TrendingUp,
  AlertTriangle,
  ArrowUpRight,
  ArrowDownRight,
  Minus,
  Radio,
  AlertCircle,
  DollarSign,
  CalendarRange,
  RefreshCw,
  Search,
  X,
  ChevronRight,
  Building2,
  Sparkles,
  Zap,
} from "lucide-react";
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  Legend,
  Area,
  AreaChart,
} from "recharts";

// ── Severity config ─────────────────────────────────────────────────

const severityConfig: Record<string, { border: string; bg: string; text: string; dot: string; label: string; ring: string }> = {
  critical: { border: "border-l-red-500", bg: "bg-red-50", text: "text-red-700", dot: "bg-red-500", label: "Critical", ring: "#ef4444" },
  high:     { border: "border-l-orange-400", bg: "bg-orange-50", text: "text-orange-700", dot: "bg-orange-400", label: "High", ring: "#f97316" },
  medium:   { border: "border-l-amber-400", bg: "bg-amber-50", text: "text-amber-700", dot: "bg-amber-400", label: "Medium", ring: "#f59e0b" },
  low:      { border: "border-l-green-500", bg: "bg-green-50", text: "text-green-700", dot: "bg-green-500", label: "Low", ring: "#22c55e" },
};

const severityOrder = { critical: 0, high: 1, medium: 2, low: 3 };

const trendIcon: Record<string, any> = { rising: ArrowUpRight, stable: Minus, declining: ArrowDownRight };
const trendColor: Record<string, string> = { rising: "text-green-600", stable: "text-gray-400", declining: "text-red-500" };

// ── City Card ───────────────────────────────────────────────────────

function CityCard({ city, onClick }: { city: CityIntelligence; onClick: () => void }) {
  const cfg = severityConfig[city.severity] || severityConfig.low;
  const TrendIcon = trendIcon[city.trend] || Minus;
  const tColor = trendColor[city.trend] || "text-gray-400";
  const animatedScore = useAnimatedValue(city.demand_score, 700);

  const scoreColor =
    city.severity === "critical" ? "#ef4444" :
    city.severity === "high" ? "#f97316" :
    city.severity === "medium" ? "#f59e0b" : "#22c55e";

  return (
    <button
      onClick={onClick}
      className={cn(
        "group relative w-full text-left rounded-xl border border-gray-200 bg-white p-5 transition-all duration-200",
        "hover:shadow-lg hover:-translate-y-0.5 hover:border-gray-300",
        "border-l-4",
        cfg.border
      )}
    >
      {/* Top row */}
      <div className="flex items-start justify-between gap-3 mb-3">
        <div className="flex items-center gap-2 min-w-0">
          <div className={cn("rounded-lg p-2", cfg.bg)}>
            <MapPin className={cn("h-4 w-4", cfg.text)} />
          </div>
          <div className="min-w-0">
            <p className="text-sm font-bold text-gray-900">{city.city}</p>
            <p className="text-[11px] text-gray-400">{city.signal_count} signals</p>
          </div>
        </div>

        {/* Animated score ring */}
        <AnimatedScoreRing
          score={city.demand_score}
          color={scoreColor}
          size={12}
          strokeWidth={2.5}
          duration={700}
        />
      </div>

      {/* Animated score bar */}
      <div className="h-1.5 w-full rounded-full bg-gray-100 overflow-hidden mb-3">
        <div
          className="h-full rounded-full"
          style={{ width: `${Math.round(animatedScore)}%`, backgroundColor: scoreColor }}
        />
      </div>

      {/* Badge row */}
      <div className="flex flex-wrap items-center gap-1.5 mb-3">
        <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-bold", cfg.bg, cfg.text)}>
          <span className={cn("h-1.5 w-1.5 rounded-full", cfg.dot)} />
          {cfg.label}
        </span>
        <span className={cn("inline-flex items-center gap-1 rounded-full bg-gray-50 px-2 py-0.5 text-[10px] font-semibold", tColor)}>
          <TrendIcon className="h-3 w-3" />
          {city.trend}
        </span>
        {city.anomaly.has_anomaly && (
          <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2 py-0.5 text-[10px] font-semibold text-red-600">
            <AlertCircle className="h-3 w-3" />
            Anomaly
          </span>
        )}
      </div>

      {/* Categories */}
      {city.top_categories.length > 0 && (
        <div className="flex flex-wrap gap-1 mb-3">
          {city.top_categories.map(([cat, count]) => (
            <span key={cat} className="rounded-md bg-gray-100 px-1.5 py-0.5 text-[10px] font-medium text-gray-600">
              {cat} ({count})
            </span>
          ))}
        </div>
      )}

      {/* Metrics row */}
      <div className="grid grid-cols-2 gap-2 text-[11px] text-gray-500">
        <span className="flex items-center gap-1">
          <TrendingUp className="h-3 w-3" />
          +{city.avg_impact_pct}% avg impact
        </span>
        {city.nearest_event && (
          <span className="flex items-center gap-1 truncate">
            <CalendarRange className="h-3 w-3" />
            {city.days_to_nearest_event != null && city.days_to_nearest_event <= 14
              ? `${city.days_to_nearest_event}d away`
              : "Upcoming"}
          </span>
        )}
        {city.revenue_impact && (
          <span className="flex items-center gap-1">
            <DollarSign className="h-3 w-3 text-green-500" />
            ₹{(city.revenue_impact.total_revenue_impact_inr / 1000).toFixed(0)}K
          </span>
        )}
        <span className="flex items-center gap-1">
          <Building2 className="h-3 w-3" />
          {city.forecast_count} forecasts
        </span>
      </div>
    </button>
  );
}

// ── City Detail Modal ────────────────────────────────────────────────

function CityDetailModal({ city, onClose }: { city: CityIntelligence; onClose: () => void }) {
  const [detail, setDetail] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api.intelligence
      .cityDetail(city.city)
      .then(setDetail)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [city.city]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  const cfg = severityConfig[city.severity] || severityConfig.low;

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 backdrop-blur-sm p-4"
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div className="relative w-full max-w-3xl max-h-[90vh] overflow-y-auto rounded-2xl bg-white shadow-2xl animate-slide-up">
        {/* Header */}
        <div className="sticky top-0 z-10 flex items-start justify-between gap-4 border-b border-gray-100 bg-white px-6 py-4">
          <div className="flex items-center gap-3">
            <div className={cn("rounded-xl p-2.5", cfg.bg)}>
              <MapPin className={cn("h-5 w-5", cfg.text)} />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-lg font-bold text-gray-900">{city.city}</h2>
                <span className={cn("inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[11px] font-bold", cfg.bg, cfg.text)}>
                  <span className={cn("h-1.5 w-1.5 rounded-full", cfg.dot)} />
                  {cfg.label} ({city.demand_score})
                </span>
              </div>
              <p className="text-xs text-gray-400 mt-0.5">
                {city.signal_count} signals · {city.trend} trend
                {city.anomaly.has_anomaly && " · Anomaly detected"}
              </p>
            </div>
          </div>
          <button onClick={onClose} aria-label="Close" className="rounded-lg p-1.5 text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-colors flex-shrink-0">
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="px-6 py-5 space-y-6">
          {/* Score breakdown */}
          <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
            {[
              { label: "Density", value: city.components.density },
              { label: "Impact", value: city.components.impact },
              { label: "Confidence", value: city.components.confidence },
              { label: "Proximity", value: city.components.proximity_bonus, max: 10 },
              { label: "Diversity", value: city.components.diversity_bonus, max: 8 },
            ].map((c) => (
              <div key={c.label} className="rounded-lg bg-gray-50 p-3 text-center">
                <p className="text-[10px] text-gray-400 uppercase font-semibold tracking-wide">{c.label}</p>
                <p className="text-lg font-bold text-gray-800 mt-0.5">{c.value}</p>
              </div>
            ))}
          </div>

          {/* Revenue & Staffing Impact */}
          {city.revenue_impact && (
            <div className="rounded-xl border border-gray-200 bg-gray-50 p-4">
              <p className="text-[11px] font-semibold uppercase tracking-wide text-gray-400 mb-3 flex items-center gap-1.5">
                <DollarSign className="h-3.5 w-3.5" />
                Revenue Impact
              </p>
              <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
                <div className="text-center">
                  <p className="text-[10px] text-gray-400 uppercase font-semibold">Room Revenue</p>
                  <p className="text-sm font-bold text-green-600 mt-0.5">
                    ₹{(city.revenue_impact.room_revenue_inr / 1000).toFixed(0)}K
                  </p>
                </div>
                <div className="text-center">
                  <p className="text-[10px] text-gray-400 uppercase font-semibold">Ancillary</p>
                  <p className="text-sm font-bold text-amber-600 mt-0.5">
                    ₹{(city.revenue_impact.ancillary_revenue_inr / 1000).toFixed(0)}K
                  </p>
                </div>
                <div className="text-center">
                  <p className="text-[10px] text-gray-400 uppercase font-semibold">Total Impact</p>
                  <p className="text-sm font-bold text-brand-600 mt-0.5">
                    ₹{(city.revenue_impact.total_revenue_impact_inr / 1000).toFixed(0)}K
                  </p>
                </div>
                <div className="text-center">
                  <p className="text-[10px] text-gray-400 uppercase font-semibold">RevPAR Lift</p>
                  <p className="text-sm font-bold text-pulse-600 mt-0.5">+{city.revenue_impact.revpar_lift_pct}%</p>
                </div>
              </div>
            </div>
          )}

          {/* Categories */}
          {city.top_categories.length > 0 && (
            <div>
              <p className="section-label mb-2">Signal Categories</p>
              <div className="flex flex-wrap gap-2">
                {city.top_categories.map(([cat, count]) => (
                  <span key={cat} className="rounded-lg bg-brand-50 px-3 py-1.5 text-xs font-medium text-brand-700">
                    {cat} · {count} signals
                  </span>
                ))}
              </div>
            </div>
          )}

          {/* Anomaly */}
          {city.anomaly.has_anomaly && (
            <div className={cn("rounded-xl border p-4", city.anomaly.severity === "high" ? "border-red-200 bg-red-50" : "border-amber-200 bg-amber-50")}>
              <div className="flex items-center gap-1.5 mb-1">
                <AlertCircle className={cn("h-4 w-4", city.anomaly.severity === "high" ? "text-red-600" : "text-amber-600")} />
                <p className={cn("text-[11px] font-semibold uppercase tracking-wide", city.anomaly.severity === "high" ? "text-red-700" : "text-amber-700")}>
                  Anomaly Detected
                </p>
              </div>
              <p className="text-xs text-gray-700">{city.anomaly.summary}</p>
              {city.anomaly.details.length > 0 && (
                <div className="mt-2 space-y-1">
                  {city.anomaly.details.slice(0, 3).map((a: any, i: number) => (
                    <p key={i} className="text-[11px] text-gray-500">
                      {a.date}: {a.type} ({a.severity})
                    </p>
                  ))}
                </div>
              )}
            </div>
          )}

          {/* Upcoming Signals Timeline */}
          {loading ? (
            <div className="space-y-2">
              {[...Array(3)].map((_, i) => <div key={i} className="h-8 rounded-lg shimmer" />)}
            </div>
          ) : detail?.signal_timeline && detail.signal_timeline.length > 0 ? (
            <div>
              <p className="section-label mb-2">Upcoming Events</p>
              <div className="space-y-1.5">
                {detail.signal_timeline.slice(0, 8).map((s: any) => (
                  <div key={s.id} className="flex items-center gap-3 rounded-lg border border-gray-100 px-3 py-2.5 hover:border-gray-200 transition-colors">
                    <Radio className="h-3.5 w-3.5 text-brand-500 flex-shrink-0" />
                    <div className="flex-1 min-w-0">
                      <p className="text-xs font-medium text-gray-800 truncate">{s.title}</p>
                      <div className="flex items-center gap-2 text-[10px] text-gray-400">
                        <span className="font-medium">{s.category}</span>
                        {s.impact_pct && <span>+{s.impact_pct}% impact</span>}
                        {s.event_start && <span>{formatDate(s.event_start)}</span>}
                      </div>
                    </div>
                    {s.confidence != null && (
                      <span className="text-[11px] font-semibold text-brand-600">{Math.round(s.confidence * 100)}%</span>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ) : null}

          {/* Insights */}
          {detail?.insights && detail.insights.length > 0 && (
            <div className="rounded-xl border border-brand-100 bg-brand-50 px-4 py-3">
              <div className="flex items-center gap-1.5 mb-1.5">
                <Sparkles className="h-3.5 w-3.5 text-brand-600" />
                <p className="text-[11px] font-semibold text-brand-700 uppercase tracking-wide">AI Insights</p>
              </div>
              <ul className="space-y-1">
                {detail.insights.map((insight: string, i: number) => (
                  <li key={i} className="text-xs text-brand-800 flex items-start gap-1.5">
                    <span className="text-brand-500 mt-0.5">•</span>
                    {insight}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

// ── Main Page ────────────────────────────────────────────────────────

export default function IntelligencePage() {
  const [cities, setCities] = useState<CityIntelligence[]>([]);
  const [trends, setTrends] = useState<IntelligenceTrends | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedCity, setSelectedCity] = useState<CityIntelligence | null>(null);
  const [searchQuery, setSearchQuery] = useState("");
  const [sortBy, setSortBy] = useState<"score" | "signals" | "impact" | "name">("score");
  const [trendCity, setTrendCity] = useState<string>("all");

  const loadData = useCallback(async () => {
    setLoading(true);
    try {
      const [heatmapData, trendsData] = await Promise.all([
        api.intelligence.heatmap({ min_signals: 1 }),
        api.intelligence.trends({ days_back: 30 }),
      ]);
      setCities(heatmapData.cities || []);
      setTrends(trendsData);
    } catch {
      // fallback — empty state handled by UI
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { loadData(); }, [loadData]);

  // ── Live WebSocket auto-refresh ──────────────────────────────────
  const { isConnected, subscribe } = useWebSocket();
  const [isLiveRefreshing, setIsLiveRefreshing] = useState(false);
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    return subscribe((msg) => {
      // Only react to new signals — they affect city demand scores
      if (msg.type !== "signals:new" || !Array.isArray(msg.data)) return;
      if (msg.data.length === 0) return;

      // Debounce: wait 2s after last signal batch before re-fetching
      if (debounceRef.current) clearTimeout(debounceRef.current);
      debounceRef.current = setTimeout(async () => {
        setIsLiveRefreshing(true);
        try {
          const [heatmapData, trendsData] = await Promise.all([
            api.intelligence.heatmap({ min_signals: 1 }),
            api.intelligence.trends({ days_back: 30 }),
          ]);
          setCities(heatmapData.cities || []);
          setTrends(trendsData);
        } catch {
          // silent — keep stale data on failure
        } finally {
          setIsLiveRefreshing(false);
        }
      }, 2000);
    });
  }, [subscribe]);

  // Cleanup debounce on unmount
  useEffect(() => {
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, []);

  // Check URL for ?city= param to auto-select city
  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const cityParam = params.get("city");
    if (cityParam && cities.length > 0) {
      const found = cities.find((c) => c.city.toLowerCase() === cityParam.toLowerCase());
      if (found) setSelectedCity(found);
    }
  }, [cities]);

  // Filter and sort
  const filteredCities = cities
    .filter((c) =>
      c.city.toLowerCase().includes(searchQuery.toLowerCase())
    )
    .sort((a, b) => {
      switch (sortBy) {
        case "score": return b.demand_score - a.demand_score;
        case "signals": return b.signal_count - a.signal_count;
        case "impact": return b.avg_impact_pct - a.avg_impact_pct;
        case "name": return a.city.localeCompare(b.city);
        default: return b.demand_score - a.demand_score;
      }
    });

  // Aggregate stats
  const avgScore = cities.length > 0
    ? Math.round(cities.reduce((s, c) => s + c.demand_score, 0) / cities.length)
    : 0;
  const totalSignals = cities.reduce((s, c) => s + c.signal_count, 0);
  const criticalCities = cities.filter((c) => c.severity === "critical").length;
  const anomalyCities = cities.filter((c) => c.anomaly.has_anomaly).length;

  // Trend chart data
  const trendChartData = (trends?.trend_points || []).slice(-30).map((p: TrendPoint) => ({
    date: new Date(p.date).toLocaleDateString("en-IN", { day: "numeric", month: "short" }),
    score: p.demand_score,
    signals: p.signal_count,
  }));

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <BrainCircuit className="h-6 w-6 text-brand-600" />
            <h1 className="text-2xl font-bold text-gray-900">Signals Intelligence</h1>
            {/* Live badge */}
            <span className={cn(
              "flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-[10px] font-bold transition-all duration-300",
              isConnected
                ? "bg-green-50 text-green-700 border border-green-200"
                : "bg-red-50 text-red-700 border border-red-200"
            )}>
              <span className={cn(
                "h-1.5 w-1.5 rounded-full",
                isConnected ? "bg-green-500 animate-pulse" : "bg-red-400"
              )} />
              {isConnected ? "Live" : "Offline"}
            </span>
            {/* Auto-refreshing indicator */}
            {isLiveRefreshing && (
              <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 text-brand-600 px-2.5 py-0.5 text-[10px] font-bold border border-brand-200 animate-fade-in">
                <RefreshCw className="h-3 w-3 animate-spin" />
                Updating
              </span>
            )}
          </div>
          <p className="text-sm text-gray-400 mt-0.5">
            Real-time city demand heatmap, anomaly detection, and revenue impact analysis
          </p>
        </div>
        <div className="flex items-center gap-3">
          {/* Connection status */}
          <div className="flex items-center gap-2 text-xs text-gray-400">
            <Zap className={cn("h-3.5 w-3.5", isConnected ? "text-green-500" : "text-gray-300")} />
            <span>{isConnected ? "Connected" : "Disconnected"}</span>
          </div>
          <button
            onClick={loadData}
            disabled={loading}
            className="btn-secondary flex items-center gap-2"
          >
            <RefreshCw className={cn("h-4 w-4", (loading || isLiveRefreshing) && "animate-spin")} />
            Refresh
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
        <div className="card p-4">
          <p className="text-[11px] text-gray-400 uppercase font-semibold tracking-wide">Cities Tracked</p>
          <p className="text-2xl font-bold text-gray-900 mt-1">{cities.length}</p>
        </div>
        <div className="card p-4">
          <p className="text-[11px] text-gray-400 uppercase font-semibold tracking-wide">Avg Demand Score</p>
          <p className="text-2xl font-bold text-brand-600 mt-1">{avgScore}</p>
        </div>
        <div className="card p-4">
          <p className="text-[11px] text-gray-400 uppercase font-semibold tracking-wide">Total Signals</p>
          <p className="text-2xl font-bold text-gray-900 mt-1">{totalSignals}</p>
        </div>
        <div className="card p-4">
          <p className="text-[11px] text-gray-400 uppercase font-semibold tracking-wide">Anomalies</p>
          <p className={cn("text-2xl font-bold mt-1", anomalyCities > 0 ? "text-red-600" : "text-green-600")}>
            {anomalyCities}
          </p>
        </div>
      </div>

      {/* Search & Sort */}
      <div className="flex flex-col sm:flex-row items-start sm:items-center gap-3">
        <div className="relative flex-1 max-w-sm">
          <Search className="absolute left-3 top-1/2 -translate-y-1/2 h-4 w-4 text-gray-400" />
          <input
            type="text"
            placeholder="Search cities..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="input pl-9 text-sm"
          />
        </div>
        <div className="flex items-center gap-2">
          <span className="text-xs text-gray-400 font-medium">Sort:</span>
          {(["score", "signals", "impact", "name"] as const).map((opt) => (
            <button
              key={opt}
              onClick={() => setSortBy(opt)}
              className={cn(
                "rounded-lg px-3 py-1.5 text-xs font-medium transition-colors",
                sortBy === opt ? "bg-brand-100 text-brand-700" : "bg-gray-100 text-gray-500 hover:bg-gray-200"
              )}
            >
              {opt === "score" ? "Score" : opt === "signals" ? "Signals" : opt === "impact" ? "Impact" : "Name"}
            </button>
          ))}
        </div>
      </div>

      {/* Main Content */}
      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {[...Array(6)].map((_, i) => (
            <div key={i} className="card p-5">
              <div className="h-24 rounded-lg shimmer" />
              <div className="mt-3 h-12 rounded-lg shimmer" />
            </div>
          ))}
        </div>
      ) : filteredCities.length > 0 ? (
        <>
          {/* City Heatmap Grid */}
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
            {filteredCities.map((city) => (
              <CityCard
                key={city.city}
                city={city}
                onClick={() => setSelectedCity(city)}
              />
            ))}
          </div>

          {/* Trend Chart & Stats Row */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            {/* Demand Score Trend */}
            <div className="card p-6">
              <div className="flex items-center justify-between mb-5">
                <div>
                  <h3 className="text-base font-semibold text-gray-900">Demand Score Trend</h3>
                  <p className="text-xs text-gray-400 mt-0.5">
                    {trends?.trend_direction === "rising" ? "Demand accelerating" :
                     trends?.trend_direction === "declining" ? "Demand declining" : "Demand stable"}
                  </p>
                </div>
                {trends && (
                  <div className="flex items-center gap-2">
                    <span className="text-xs text-gray-400">Avg</span>
                    <span className="text-lg font-bold text-gray-900">{trends.avg_score}</span>
                  </div>
                )}
              </div>
              <div className="h-52">
                {trendChartData.length > 0 ? (
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={trendChartData} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
                      <defs>
                        <linearGradient id="scoreGrad" x1="0" y1="0" x2="0" y2="1">
                          <stop offset="0%" stopColor="#3b82f6" stopOpacity={0.2} />
                          <stop offset="100%" stopColor="#3b82f6" stopOpacity={0.02} />
                        </linearGradient>
                      </defs>
                      <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                      <XAxis dataKey="date" tick={{ fontSize: 10, fill: "#94a3b8" }} tickLine={false} axisLine={false} interval="preserveStartEnd" />
                      <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: "#94a3b8" }} tickLine={false} axisLine={false} tickFormatter={(v) => `${v}`} />
                      <Tooltip contentStyle={{ borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 12 }} />
                      <Area type="monotone" dataKey="score" stroke="#3b82f6" strokeWidth={2} fill="url(#scoreGrad)" dot={false} activeDot={{ r: 4, fill: "#3b82f6", stroke: "#fff", strokeWidth: 2 }} />
                    </AreaChart>
                  </ResponsiveContainer>
                ) : (
                  <div className="h-full flex items-center justify-center text-sm text-gray-400">
                    No trend data available
                  </div>
                )}
              </div>
            </div>

            {/* Insights Panel */}
            <div className="card p-6">
              <div className="flex items-center justify-between mb-5">
                <div>
                  <h3 className="text-base font-semibold text-gray-900">Intelligence Insights</h3>
                  <p className="text-xs text-gray-400 mt-0.5">AI-generated recommendations</p>
                </div>
                <Sparkles className="h-4 w-4 text-brand-500" />
              </div>
              <div className="space-y-3">
                {criticalCities > 0 && (
                  <div className="rounded-lg border border-red-100 bg-red-50 p-3">
                    <div className="flex items-center gap-1.5 mb-1">
                      <AlertTriangle className="h-4 w-4 text-red-500" />
                      <p className="text-xs font-semibold text-red-700">Critical Cities</p>
                    </div>
                    <p className="text-xs text-red-600">
                      {criticalCities} cit{criticalCities > 1 ? "ies" : "y"} require immediate attention
                    </p>
                  </div>
                )}
                {anomalyCities > 0 && (
                  <div className="rounded-lg border border-amber-100 bg-amber-50 p-3">
                    <div className="flex items-center gap-1.5 mb-1">
                      <AlertCircle className="h-4 w-4 text-amber-500" />
                      <p className="text-xs font-semibold text-amber-700">Anomalies Detected</p>
                    </div>
                    <p className="text-xs text-amber-600">
                      {anomalyCities} cit{anomalyCities > 1 ? "ies" : "y"} show unusual signal patterns
                    </p>
                  </div>
                )}
                {filteredCities.filter((c) => c.trend === "rising").length > 0 && (
                  <div className="rounded-lg border border-green-100 bg-green-50 p-3">
                    <div className="flex items-center gap-1.5 mb-1">
                      <TrendingUp className="h-4 w-4 text-green-500" />
                      <p className="text-xs font-semibold text-green-700">Rising Demand</p>
                    </div>
                    <p className="text-xs text-green-600">
                      {filteredCities.filter((c) => c.trend === "rising").length} cities show accelerating demand
                    </p>
                  </div>
                )}
                {totalSignals > 0 && (
                  <div className="rounded-lg border border-brand-100 bg-brand-50 p-3">
                    <div className="flex items-center gap-1.5 mb-1">
                      <Radio className="h-4 w-4 text-brand-500" />
                      <p className="text-xs font-semibold text-brand-700">Signal Velocity</p>
                    </div>
                    <p className="text-xs text-brand-600">
                      {trends?.signal_velocity.toFixed(1) || "0"} signals/day · {trends?.peak_score || 0} peak score
                    </p>
                  </div>
                )}
                {trends?.insights && trends.insights.length > 0 && (
                  <div className="rounded-xl border border-brand-100 bg-brand-50 px-4 py-3">
                    <ul className="space-y-1.5">
                      {trends.insights.map((insight: string, i: number) => (
                        <li key={i} className="text-xs text-brand-800 flex items-start gap-1.5">
                          <span className="text-brand-500 mt-0.5">•</span>
                          {insight}
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </div>
            </div>
          </div>
        </>
      ) : (
        <div className="card p-12 text-center">
          <BrainCircuit className="h-16 w-16 mx-auto mb-4 text-gray-200" />
          <h3 className="text-lg font-semibold text-gray-600">No Intelligence Data</h3>
          <p className="text-sm text-gray-400 mt-1 max-w-md mx-auto">
            Poll signal sources from the Signals page to generate city demand scores and intelligence insights.
          </p>
        </div>
      )}

      {/* City Detail Modal */}
      {selectedCity && (
        <CityDetailModal city={selectedCity} onClose={() => setSelectedCity(null)} />
      )}
    </div>
  );
}
