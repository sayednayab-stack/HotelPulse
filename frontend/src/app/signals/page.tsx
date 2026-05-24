"use client";

import { useState, useEffect, useCallback } from "react";
import { SignalFeed } from "@/components/dashboard/SignalFeed";
import { api } from "@/lib/api-client";
import { Signal } from "@/types";
import { Radio, RefreshCw, Plus, Zap, Loader2 } from "lucide-react";

interface SourceMeta {
  id: string;
  name: string;
  icon: string;
  desc: string;
  color: string;
}

const SOURCES: SourceMeta[] = [
  { id: "sports",    name: "Sports Fixtures",   icon: "🏏", desc: "IPL, ISL, Cricket, Kabaddi schedules",       color: "blue"   },
  { id: "festivals", name: "Festival Calendar",  icon: "🪔", desc: "Indian festivals, muhurat dates, pilgrimage", color: "purple" },
  { id: "news",      name: "News Monitor",       icon: "📰", desc: "MICE events, corporate, infrastructure",      color: "cyan"   },
  { id: "weather",   name: "Weather Patterns",   icon: "🌤️", desc: "Monsoon, summer/winter peaks",               color: "amber"  },
  { id: "social",    name: "Social Trends",      icon: "📱", desc: "Viral destinations, OTA flash sales",         color: "rose"   },
];

export default function SignalsPage() {
  const [signals, setSignals] = useState<Signal[]>([]);
  const [polling, setPolling] = useState<string | null>(null);
  const [pollingAll, setPollingAll] = useState(false);
  const [loading, setLoading] = useState(true);
  const [lastPolled, setLastPolled] = useState<Record<string, string>>({});
  const [signalCounts, setSignalCounts] = useState<Record<string, number>>({});

  const fetchSignals = useCallback(async () => {
    try {
      const data: any = await api.signals.list();
      const items: Signal[] = Array.isArray(data) ? data : (data?.items ?? []);
      setSignals(items);

      // Compute per-source counts
      const counts: Record<string, number> = {};
      for (const s of items) {
        const src = s.category ?? "other";
        counts[src] = (counts[src] ?? 0) + 1;
      }
      setSignalCounts(counts);
    } catch {
      // backend unavailable — leave existing state
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { fetchSignals(); }, [fetchSignals]);

  async function handlePoll(sourceType: string) {
    setPolling(sourceType);
    try {
      await api.signals.poll(sourceType);
      setLastPolled((prev) => ({ ...prev, [sourceType]: new Date().toLocaleTimeString() }));
      await fetchSignals();
    } catch {
      // silently ignore — user can retry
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
        // continue to next source even if one fails
      }
    }
    setPolling(null);
    await fetchSignals();
    setPollingAll(false);
  }

  const highImpact = signals.filter((s) => (s.expected_impact_pct ?? 0) >= 15).length;
  const cities = new Set(signals.map((s) => s.city).filter(Boolean)).size;
  const today = new Date().toDateString();
  const todayCount = signals.filter(
    (s) => s.detected_at && new Date(s.detected_at).toDateString() === today
  ).length;

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Signals</h1>
          <p className="text-sm text-gray-500 mt-1">
            Monitor and manage demand signals from multiple data sources
          </p>
        </div>
        <button className="flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 transition-colors">
          <Plus className="h-4 w-4" />
          Add Source
        </button>
      </div>

      {/* Summary */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="card p-4">
          <p className="stat-label">Active Sources</p>
          <p className="stat-value text-brand-600">5</p>
          <p className="text-xs text-gray-400 mt-1">Sports, Festivals, News, Weather, Social</p>
        </div>
        <div className="card p-4">
          <p className="stat-label">Signals Today</p>
          <p className="stat-value text-gray-900">{loading ? "—" : todayCount}</p>
          <p className="text-xs text-gray-400 mt-1">
            {signals.length} total in database
          </p>
        </div>
        <div className="card p-4">
          <p className="stat-label">High Impact</p>
          <p className="stat-value text-pulse-600">{loading ? "—" : highImpact}</p>
          <p className="text-xs text-gray-400 mt-1">Signals &gt; 15% impact</p>
        </div>
        <div className="card p-4">
          <p className="stat-label">Cities Covered</p>
          <p className="stat-value text-green-600">{loading ? "—" : cities}</p>
          <p className="text-xs text-gray-400 mt-1">Unique cities with signals</p>
        </div>
      </div>

      {/* Signal Sources Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2">
          <div className="card p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold text-gray-900">Signal Sources</h3>
              <button
                onClick={handlePollAll}
                disabled={pollingAll}
                className="flex items-center gap-2 text-sm text-brand-600 hover:text-brand-700 disabled:opacity-50"
              >
                <RefreshCw className={`h-4 w-4 ${pollingAll ? "animate-spin" : ""}`} />
                Poll All
              </button>
            </div>

            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {SOURCES.map((source) => {
                const count = signalCounts[source.id] ?? 0;
                const isPolling = polling === source.id;
                return (
                  <div
                    key={source.id}
                    className="rounded-lg border border-gray-200 p-4 hover:border-gray-300 transition-all"
                  >
                    <div className="flex items-start justify-between">
                      <div className="flex items-center gap-3">
                        <span className="text-2xl">{source.icon}</span>
                        <div>
                          <p className="font-medium text-gray-900">{source.name}</p>
                          <p className="text-xs text-gray-500">{source.desc}</p>
                        </div>
                      </div>
                      <button
                        onClick={() => handlePoll(source.id)}
                        disabled={isPolling || pollingAll}
                        className="rounded-lg p-2 text-gray-400 hover:text-brand-600 hover:bg-brand-50 transition-colors disabled:opacity-50"
                        title={`Poll ${source.name}`}
                      >
                        {isPolling ? (
                          <Loader2 className="h-4 w-4 animate-spin" />
                        ) : (
                          <Zap className="h-4 w-4" />
                        )}
                      </button>
                    </div>
                    <div className="mt-3 flex items-center justify-between">
                      <span className="text-xs text-gray-400">
                        {count} signal{count !== 1 ? "s" : ""}
                        {lastPolled[source.id] && (
                          <span className="ml-1 text-green-600">
                            · polled {lastPolled[source.id]}
                          </span>
                        )}
                      </span>
                      <button className="text-xs font-medium text-brand-600 hover:text-brand-700">
                        Configure
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Right Column — Recent Signals */}
        <div className="card p-6">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-lg font-semibold text-gray-900">Recent Signals</h3>
            {loading && <Loader2 className="h-4 w-4 animate-spin text-gray-400" />}
          </div>
          {signals.length === 0 && !loading ? (
            <div className="py-6 text-center">
              <Radio className="mx-auto h-8 w-8 text-gray-300" />
              <p className="mt-2 text-sm text-gray-500">No signals yet</p>
              <p className="text-xs text-gray-400">
                Click the <Zap className="inline h-3 w-3" /> button on a source to fetch signals
              </p>
            </div>
          ) : (
            <SignalFeed signals={signals.slice(0, 20)} onPoll={handlePoll} />
          )}
        </div>
      </div>
    </div>
  );
}
