"use client";

import { useState, useEffect, useCallback, useMemo, useRef } from "react";
import { SignalFeed } from "@/components/dashboard/SignalFeed";
import { api } from "@/lib/api-client";
import { useWebSocket } from "@/lib/websocket-context";
import { Signal } from "@/types";
import {
  Radio, RefreshCw, Plus, Zap, Loader2, Wifi, WifiOff,
  MapPin, TrendingUp, Clock, Layers,
} from "lucide-react";
import { cn, sortSignalsByLatest, sortSignalsByCategory, sortSignalsByImpact } from "@/lib/utils";
import { useToast } from "@/lib/toast-context";

interface SourceMeta {
  id: string;
  name: string;
  icon: string;
  desc: string;
  color: string;
  dotColor: string;
}

const SOURCES: SourceMeta[] = [
  { id: "sports",    name: "Sports Fixtures",   icon: "🏏", desc: "IPL, ISL, Cricket, Kabaddi",          color: "border-blue-200 hover:border-blue-400 hover:bg-blue-50",     dotColor: "bg-blue-500"   },
  { id: "festivals", name: "Festival Calendar",  icon: "🪔", desc: "Festivals, muhurats, pilgrimages",    color: "border-purple-200 hover:border-purple-400 hover:bg-purple-50", dotColor: "bg-purple-500" },
  { id: "news",      name: "News Monitor",       icon: "📰", desc: "MICE, corporate, infrastructure",     color: "border-cyan-200 hover:border-cyan-400 hover:bg-cyan-50",      dotColor: "bg-cyan-500"   },
  { id: "weather",   name: "Weather Patterns",   icon: "🌤️", desc: "Monsoon, summer & winter peaks",      color: "border-amber-200 hover:border-amber-400 hover:bg-amber-50",   dotColor: "bg-amber-500"  },
  { id: "social",    name: "Social Trends",      icon: "📱", desc: "Viral destinations, OTA flash sales", color: "border-rose-200 hover:border-rose-400 hover:bg-rose-50",      dotColor: "bg-rose-500"   },
];

// Maps backend signal categories → frontend source ids so counts show correctly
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

function computeCounts(signals: Signal[]): Record<string, number> {
  const counts: Record<string, number> = {};
  for (const s of signals) {
    const src = CATEGORY_TO_SOURCE[s.category ?? "other"] ?? "other";
    counts[src] = (counts[src] ?? 0) + 1;
  }
  return counts;
}

const MAX_VISIBLE = 500;

export default function SignalsPage() {
  const [polling, setPolling]       = useState<string | null>(null);
  const [pollingAll, setPollingAll] = useState(false);
  const [lastPolled, setLastPolled] = useState<Record<string, string>>({});
  // Connection status comes from the shared WebSocket provider
  const [newSignalIds, setNewSignalIds] = useState<Set<string>>(new Set());
  const highlightTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const { addToast } = useToast();

  // -------------------------------------------------------------------
  // WebSocket: receive real-time signals without polling
  // -------------------------------------------------------------------
  const handleWsSignals = useCallback((incoming: Signal[]) => {
    setSignals((prev) => {
      const existingIds = new Set(prev.map((s) => s.id));
      const fresh = incoming.filter((s) => !existingIds.has(s.id));
      if (fresh.length === 0) return prev;
      const merged = sortSignalsByLatest([...fresh, ...prev]).slice(0, MAX_VISIBLE);
      return merged;
    });

    // Mark new IDs for brief highlight
    const ids = new Set(incoming.map((s) => s.id));
    setNewSignalIds((prev) => {
      const next = new Set(prev);
      ids.forEach((id) => next.add(id));
      return next;
    });

    // Clear highlight after 3 s (store timer for cleanup)
    if (highlightTimerRef.current) clearTimeout(highlightTimerRef.current);
    highlightTimerRef.current = setTimeout(() => {
      setNewSignalIds((prev) => {
        const next = new Set(prev);
        ids.forEach((id) => next.delete(id));
        return next;
      });
      highlightTimerRef.current = null;
    }, 3000);
  }, []);

  // Clean up highlight timer on unmount
  useEffect(() => {
    return () => {
      if (highlightTimerRef.current) {
        clearTimeout(highlightTimerRef.current);
      }
    };
  }, []);

  const { isConnected, subscribe, cachedSignals } = useWebSocket();

  // Hydration-safe initial state (localStorage not available during SSR).
  // Start empty on both server & client, then hydrate from cache after mount.
  const [signals, setSignals] = useState<Signal[]>([]);
  const [loading, setLoading] = useState(true);
  const [mounted, setMounted]   = useState(false);

  useEffect(() => {
    setMounted(true);
    // Hydrate from localStorage cache immediately after mount (before REST)
    if (cachedSignals.length > 0) {
      setSignals(cachedSignals);
      setLoading(false);
    }
  }, []); // eslint-disable-line react-hooks/exhaustive-deps

  // Subscribe to signal updates from the shared WebSocket
  useEffect(() => {
    return subscribe((msg) => {
      if (msg.type === "signals:new" && Array.isArray(msg.data)) {
        handleWsSignals(msg.data);
      }
    });
  }, [subscribe, handleWsSignals]);

  // -------------------------------------------------------------------
  // Initial REST fetch (loads existing signals on mount)
  // -------------------------------------------------------------------
  const fetchSignals = useCallback(async () => {
    try {
      const data: any = await api.signals.list();
      const items: Signal[] = Array.isArray(data) ? data : (data?.items ?? []);
      setSignals(sortSignalsByLatest(items));
    } catch {
      // backend unavailable — keep existing (cached) state
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchSignals(); }, [fetchSignals]);

  // -------------------------------------------------------------------
  // Manual poll triggers (still available for on-demand ingestion)
  // -------------------------------------------------------------------
  async function handlePoll(sourceType: string) {
    setPolling(sourceType);
    try {
      const result = await api.signals.poll(sourceType);
      setLastPolled((prev) => ({ ...prev, [sourceType]: new Date().toLocaleTimeString() }));
      addToast({
        title: `${sourceType} signals polled`,
        description: `${result.signals_ingested} new, ${result.signals_skipped} duplicates skipped`,
        variant: result.signals_ingested > 0 ? "success" : "info"
      });
      // No need to refetch — WebSocket will deliver the newly ingested signals
    } catch {
      addToast({ title: "Poll failed", description: `Could not reach ${sourceType} source`, variant: "error" });
    } finally {
      setPolling(null);
    }
  }

  async function handlePollAll() {
    setPollingAll(true);
    for (const source of SOURCES) {
      setPolling(source.id);
      try {
        await api.signals.poll(source.id);
        setLastPolled((prev) => ({ ...prev, [source.id]: new Date().toLocaleTimeString() }));
      } catch {
        // continue
      }
    }
    setPolling(null);
    setPollingAll(false);
  }

  // -------------------------------------------------------------------
  // Category filter & sort mode
  // -------------------------------------------------------------------
  const [activeFilter, setActiveFilter] = useState<string | null>(null);
  type SortMode = "time" | "category" | "impact";
  const [sortMode, setSortMode] = useState<SortMode>("time");

  const filteredSignals = useMemo(() => {
    const source = !activeFilter
      ? signals
      : signals.filter((s) => {
          const mapped = CATEGORY_TO_SOURCE[s.category ?? "other"] ?? "other";
          return mapped === activeFilter;
        });
    switch (sortMode) {
      case "category":
        return sortSignalsByCategory(source);
      case "impact":
        return sortSignalsByImpact(source);
      default:
        return sortSignalsByLatest(source);
    }
  }, [signals, activeFilter, sortMode]);

  // -------------------------------------------------------------------
  // Derived stats
  // -------------------------------------------------------------------
  const signalCounts = computeCounts(signals);
  const highImpact = filteredSignals.filter((s) => (s.expected_impact_pct ?? 0) >= 15).length;
  const cities     = new Set(filteredSignals.map((s) => s.city).filter(Boolean)).size;
  const today      = new Date().toDateString();
  const todayCount = filteredSignals.filter((s) => s.detected_at && new Date(s.detected_at).toDateString() === today).length;

  return (
    <div className="space-y-6 animate-fade-in">
      {/* ================================================================ */}
      {/* Header                                                           */}
      {/* ================================================================ */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-brand-700 shadow-sm">
            <Radio className="h-5 w-5 text-white" />
          </div>
          <div>
            <h1 className="text-xl font-bold text-gray-900">Signal Intelligence</h1>
            <p className="text-sm text-gray-400">
              Real-time demand signals from {mounted && signals.length > 0 ? `${new Set(signals.map(s => CATEGORY_TO_SOURCE[s.category ?? 'other'] ?? 'other')).size}` : "5"} sources across {mounted && cities > 0 ? `${cities} cities` : "all markets"}
            </p>
          </div>
          {/* Live indicator */}
          <span
            className={cn(
              "inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-[11px] font-medium transition-colors shrink-0",
              isConnected
                ? "bg-green-50 text-green-700 border border-green-200"
                : "bg-gray-100 text-gray-500 border border-gray-200"
            )}
          >
            {isConnected ? (
              <>
                <span className="relative flex h-2 w-2">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-green-400 opacity-75" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-green-500" />
                </span>
                Live
              </>
            ) : (
              <>
                <WifiOff className="h-3 w-3" />
                Reconnecting…
              </>
            )}
          </span>
        </div>
        <div className="flex items-center gap-2">
          <button
            onClick={handlePollAll}
            disabled={pollingAll}
            className="btn-secondary text-xs px-3 py-1.5"
          >
            <RefreshCw className={cn("h-3.5 w-3.5", pollingAll && "animate-spin")} />
            Poll All
          </button>
          <button className="btn-primary text-xs px-3 py-1.5">
            <Plus className="h-3.5 w-3.5" />
            Add Source
          </button>
        </div>
      </div>

      {/* ================================================================ */}
      {/* Signal Feed — At the top, right below header                    */}
      {/* ================================================================ */}
      <div className="card p-5 sm:p-6">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between mb-5">
          <div>
            <h2 className="text-lg font-bold text-gray-900">
              {activeFilter
                ? `${SOURCES.find((s) => s.id === activeFilter)?.icon ?? ""} ${SOURCES.find((s) => s.id === activeFilter)?.name ?? "Signals"}`
                : "📡 Recent Signals"}
            </h2>
            <p className="text-xs text-gray-400 mt-0.5">
              {activeFilter
                ? `${filteredSignals.length} signal${filteredSignals.length !== 1 ? "s" : ""} — click any card for details & AI action plan`
                : `Showing ${filteredSignals.length} of ${signals.length} signals — sorted by ${sortMode}`}
            </p>
          </div>
          <div className="flex items-center gap-3 shrink-0">
            {loading && <Loader2 className="h-4 w-4 animate-spin text-gray-400" />}
            {isConnected && signals.length > 0 && (
              <span className="flex items-center gap-1.5 text-[11px] text-green-600 font-medium whitespace-nowrap">
                <span className="relative flex h-2 w-2">
                  <span className="absolute inline-flex h-full w-full animate-ping rounded-full bg-green-400 opacity-75" />
                  <span className="relative inline-flex h-2 w-2 rounded-full bg-green-500" />
                </span>
                Real-time
              </span>
            )}
            {activeFilter && (
              <button
                onClick={() => setActiveFilter(null)}
                className="text-[11px] font-medium text-brand-600 hover:text-brand-700 whitespace-nowrap"
              >
                Clear filter
              </button>
            )}
          </div>
        </div>

        {/* Inline category filter tabs */}
        <div className="flex flex-wrap items-center gap-2 mb-5 pb-4 border-b border-gray-100">
          <span className="text-[11px] font-semibold text-gray-400 uppercase tracking-wide mr-0.5">
            Filter:
          </span>
          <button
            onClick={() => setActiveFilter(null)}
            className={cn(
              "inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1 text-[11px] font-medium transition-all",
              activeFilter === null
                ? "border-gray-900 bg-gray-900 text-white shadow-sm"
                : "border-gray-200 bg-white text-gray-500 hover:border-gray-300 hover:bg-gray-50"
            )}
          >
            All
            <span className={cn(
              "rounded-full px-1.5 py-0 text-[9px] font-semibold",
              activeFilter === null ? "bg-white/20 text-white" : "bg-gray-100 text-gray-500"
            )}>
              {signals.length}
            </span>
          </button>
          {SOURCES.map((source) => {
            const count = signalCounts[source.id] ?? 0;
            const isActive = activeFilter === source.id;
            const isPolling = polling === source.id;
            return (
              <div key={source.id} className="flex items-center gap-0.5">
                <button
                  onClick={() => setActiveFilter(isActive ? null : source.id)}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-medium transition-all",
                    isActive
                      ? "border-gray-900 bg-gray-900 text-white shadow-sm"
                      : "border-gray-200 bg-white text-gray-500 hover:border-gray-300 hover:bg-gray-50"
                  )}
                >
                  <span className="text-sm leading-none">{source.icon}</span>
                  {source.name.split(" ")[0]}
                  <span className={cn(
                    "rounded-full px-1 py-0 text-[9px] font-semibold",
                    isActive ? "bg-white/20 text-white" : "bg-gray-100 text-gray-500"
                  )}>
                    {count}
                  </span>
                </button>
                <button
                  onClick={() => handlePoll(source.id)}
                  disabled={isPolling || pollingAll}
                  title={`Poll ${source.name}`}
                  className={cn(
                    "rounded-md border border-gray-200 p-1 text-gray-400 transition-all",
                    "hover:border-gray-300 hover:bg-gray-50 hover:text-brand-600",
                    (isPolling || pollingAll) && "opacity-40 cursor-not-allowed"
                  )}
                >
                  {isPolling ? (
                    <Loader2 className="h-3 w-3 animate-spin" />
                  ) : (
                    <Zap className="h-3 w-3" />
                  )}
                </button>
              </div>
            );
          })}
          <button
            onClick={handlePollAll}
            disabled={pollingAll}
            className="inline-flex items-center gap-1 rounded-lg border border-gray-200 px-2 py-1 text-[11px] font-medium text-gray-500 transition-all hover:border-gray-300 hover:bg-gray-50 hover:text-brand-600 ml-1"
          >
            <RefreshCw className={cn("h-3 w-3", pollingAll && "animate-spin")} />
            Poll All
          </button>

          {/* Sort mode toggle */}
          <span className="w-px h-5 bg-gray-200 mx-1 hidden sm:block" />
          <span className="text-[11px] font-semibold text-gray-400 uppercase tracking-wide mr-0.5 hidden sm:inline">
            Sort:
          </span>
          <div className="flex items-center gap-1">
            {(["time", "category", "impact"] as const).map((mode) => {
              const isActive = sortMode === mode;
              const icon = mode === "category" ? <Layers className="h-3 w-3" /> :
                           mode === "impact"   ? <TrendingUp className="h-3 w-3" /> :
                                                  <Clock className="h-3 w-3" />;
              return (
                <button
                  key={mode}
                  onClick={() => setSortMode(mode)}
                  className={cn(
                    "inline-flex items-center gap-1 rounded-lg border px-2 py-1 text-[11px] font-medium transition-all",
                    isActive
                      ? "border-gray-900 bg-gray-900 text-white shadow-sm"
                      : "border-gray-200 bg-white text-gray-500 hover:border-gray-300 hover:bg-gray-50"
                  )}
                  title={`Sort by ${mode}`}
                >
                  {icon}
                  <span className="hidden sm:inline capitalize">{mode}</span>
                </button>
              );
            })}
          </div>
        </div>

        {signals.length === 0 && !loading ? (
          <div className="py-16 text-center">
            <div className="mx-auto w-16 h-16 rounded-2xl bg-gray-100 flex items-center justify-center mb-4">
              <Radio className="h-8 w-8 text-gray-300" />
            </div>
            <p className="text-base font-semibold text-gray-600">No signals detected yet</p>
            <p className="text-sm text-gray-400 mt-1.5 max-w-md mx-auto">
              Click the <Zap className="inline h-3.5 w-3.5 text-brand-500" /> button next to any source to fetch the latest signals.
            </p>
          </div>
        ) : filteredSignals.length === 0 ? (
          <div className="py-16 text-center">
            <div className="mx-auto w-16 h-16 rounded-2xl bg-gray-100 flex items-center justify-center mb-4">
              <span className="text-3xl">{SOURCES.find((s) => s.id === activeFilter)?.icon ?? "📡"}</span>
            </div>
            <p className="text-base font-semibold text-gray-600">No {activeFilter} signals found</p>
            <p className="text-sm text-gray-400 mt-1.5 max-w-md mx-auto">
              There are no signals matching this category. Try <button onClick={() => setActiveFilter(null)} className="text-brand-600 font-medium hover:underline">clearing the filter</button> or polling the source to fetch new data.
            </p>
          </div>
        ) : (
          <div className="max-h-[calc(100vh-300px)] overflow-y-auto pr-1 -mr-1 space-y-3">
            <SignalFeed
              signals={filteredSignals.slice(0, 100)}
              newSignalIds={newSignalIds}
            />
            {filteredSignals.length > 100 && (
              <div className="py-4 text-center">
                <p className="text-xs text-gray-400">
                  Showing 100 of {filteredSignals.length} signals — load more coming soon
                </p>
              </div>
            )}
          </div>
        )}
      </div>

      {/* ================================================================ */}
      {/* Summary Stats                                                    */}
      {/* ================================================================ */}
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        {[
          { label: "Total Signals", value: loading ? "—" : String(filteredSignals.length), sub: activeFilter ? `Filtered from ${signals.length}` : `${signals.length} in database`, color: "text-brand-600", icon: Radio },
          { label: "Today",          value: loading ? "—" : String(todayCount),            sub: "New signals detected today",                color: "text-gray-900",   icon: Clock },
          { label: "High Impact",    value: loading ? "—" : String(highImpact),            sub: "Signals ≥ 15% occupancy lift",               color: "text-pulse-600",  icon: TrendingUp },
          { label: "Cities",         value: loading ? "—" : String(cities),                sub: "Unique cities tracked",                      color: "text-green-600",  icon: MapPin },
        ].map((stat) => {
          const Icon = stat.icon;
          return (
            <div key={stat.label} className="card p-4">
              <div className="flex items-center justify-between mb-1.5">
                <p className="stat-label text-xs">{stat.label}</p>
                <Icon className="h-3.5 w-3.5 text-gray-300" />
              </div>
              <p className={`stat-value text-xl ${stat.color}`}>{stat.value}</p>
              <p className="text-[11px] text-gray-400 mt-0.5">{stat.sub}</p>
            </div>
          );
        })}
      </div>
    </div>
  );
}
