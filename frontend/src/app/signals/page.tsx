"use client";

import { useState, useEffect, useCallback } from "react";
import { SignalFeed } from "@/components/dashboard/SignalFeed";
import { api } from "@/lib/api-client";
import { Signal } from "@/types";
import { Radio, RefreshCw, Plus, Zap, Loader2, Activity } from "lucide-react";
import { cn } from "@/lib/utils";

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

export default function SignalsPage() {
  const [signals, setSignals]       = useState<Signal[]>([]);
  const [polling, setPolling]       = useState<string | null>(null);
  const [pollingAll, setPollingAll] = useState(false);
  const [loading, setLoading]       = useState(true);
  const [lastPolled, setLastPolled] = useState<Record<string, string>>({});
  const [signalCounts, setSignalCounts] = useState<Record<string, number>>({});

  const fetchSignals = useCallback(async () => {
    try {
      const data: any = await api.signals.list();
      const items: Signal[] = Array.isArray(data) ? data : (data?.items ?? []);
      setSignals(items);
      const counts: Record<string, number> = {};
      for (const s of items) {
        const src = s.category ?? "other";
        counts[src] = (counts[src] ?? 0) + 1;
      }
      setSignalCounts(counts);
    } catch {
      // backend unavailable — keep existing state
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
      // silently ignore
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
    await fetchSignals();
    setPollingAll(false);
  }

  const highImpact = signals.filter((s) => (s.expected_impact_pct ?? 0) >= 15).length;
  const cities     = new Set(signals.map((s) => s.city).filter(Boolean)).size;
  const today      = new Date().toDateString();
  const todayCount = signals.filter((s) => s.detected_at && new Date(s.detected_at).toDateString() === today).length;

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Signals</h1>
          <p className="text-sm text-gray-400 mt-0.5">
            Monitor demand signals from multiple data sources
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={handlePollAll}
            disabled={pollingAll}
            className="btn-secondary"
          >
            <RefreshCw className={cn("h-4 w-4", pollingAll && "animate-spin")} />
            Poll All
          </button>
          <button className="btn-primary">
            <Plus className="h-4 w-4" />
            Add Source
          </button>
        </div>
      </div>

      {/* Summary */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {[
          { label: "Active Sources", value: "5",                        sub: "Sports, Festivals, News, Weather, Social", color: "text-brand-600",  icon: Activity },
          { label: "Signals Today",  value: loading ? "—" : String(todayCount), sub: `${signals.length} total in database`,   color: "text-gray-900",   icon: Zap },
          { label: "High Impact",    value: loading ? "—" : String(highImpact),  sub: "Signals ≥ 15% impact",                  color: "text-pulse-600",  icon: Radio },
          { label: "Cities Covered", value: loading ? "—" : String(cities),      sub: "Unique cities tracked",                 color: "text-green-600",  icon: Radio },
        ].map((stat) => {
          const Icon = stat.icon;
          return (
            <div key={stat.label} className="card p-5">
              <div className="flex items-center justify-between mb-2">
                <p className="stat-label">{stat.label}</p>
                <Icon className="h-4 w-4 text-gray-300" />
              </div>
              <p className={`stat-value ${stat.color}`}>{stat.value}</p>
              <p className="text-[11px] text-gray-400 mt-1">{stat.sub}</p>
            </div>
          );
        })}
      </div>

      {/* Main Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Source Cards */}
        <div className="lg:col-span-2 card p-6">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h3 className="text-base font-semibold text-gray-900">Signal Sources</h3>
              <p className="text-xs text-gray-400 mt-0.5">Click the lightning bolt to fetch latest signals</p>
            </div>
          </div>

          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {SOURCES.map((source) => {
              const count     = signalCounts[source.id] ?? 0;
              const isPolling = polling === source.id;
              const polled    = lastPolled[source.id];

              return (
                <div
                  key={source.id}
                  className={cn(
                    "rounded-xl border p-4 transition-all duration-150",
                    source.color
                  )}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-3">
                      <span className="text-2xl leading-none">{source.icon}</span>
                      <div>
                        <p className="text-sm font-semibold text-gray-900">{source.name}</p>
                        <p className="text-[11px] text-gray-500">{source.desc}</p>
                      </div>
                    </div>
                    <button
                      onClick={() => handlePoll(source.id)}
                      disabled={isPolling || pollingAll}
                      title={`Poll ${source.name}`}
                      className="rounded-lg p-2 text-gray-400 hover:text-brand-600 hover:bg-white/70 transition-colors disabled:opacity-40 flex-shrink-0"
                    >
                      {isPolling ? (
                        <Loader2 className="h-4 w-4 animate-spin" />
                      ) : (
                        <Zap className="h-4 w-4" />
                      )}
                    </button>
                  </div>

                  <div className="mt-3 flex items-center justify-between">
                    <div className="flex items-center gap-1.5">
                      <span className={cn("h-1.5 w-1.5 rounded-full flex-shrink-0", polled ? source.dotColor : "bg-gray-300")} />
                      <span className="text-[11px] text-gray-500">
                        {count} signal{count !== 1 ? "s" : ""}
                        {polled && <span className="text-green-600 ml-1">· {polled}</span>}
                      </span>
                    </div>
                    <button className="text-[11px] font-semibold text-brand-600 hover:text-brand-700">
                      Configure
                    </button>
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        {/* Recent Signals */}
        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h3 className="text-base font-semibold text-gray-900">Recent Signals</h3>
            {loading && <Loader2 className="h-4 w-4 animate-spin text-gray-400" />}
          </div>
          {signals.length === 0 && !loading ? (
            <div className="py-10 text-center">
              <div className="mx-auto w-12 h-12 rounded-xl bg-gray-100 flex items-center justify-center mb-3">
                <Radio className="h-6 w-6 text-gray-300" />
              </div>
              <p className="text-sm font-medium text-gray-600">No signals yet</p>
              <p className="text-xs text-gray-400 mt-1">
                Click <Zap className="inline h-3 w-3" /> on a source to fetch signals
              </p>
            </div>
          ) : (
            <SignalFeed signals={signals.slice(0, 20)} onPoll={handlePoll} loadingSource={polling ?? undefined} />
          )}
        </div>
      </div>
    </div>
  );
}
