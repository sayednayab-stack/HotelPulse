"use client";

import { useState, useEffect, useCallback } from "react";
import { AlertCard } from "@/components/dashboard/AlertCard";
import { api } from "@/lib/api-client";
import { SurgeAlert, AlertItem, AlertStats } from "@/types";
import { Bell, CheckCircle, Loader2, ShieldAlert, ShieldCheck, RefreshCw } from "lucide-react";

function mapAlertToSurge(a: AlertItem): SurgeAlert {
  // Map backend AlertItem → frontend SurgeAlert format
  const severityMap: Record<string, "high" | "medium" | "low"> = {
    critical: "high",
    high: "high",
    medium: "medium",
    low: "low",
  } as const;

  const confidenceLevel = severityMap[a.severity] ?? "medium";

  // Build cause breakdown from metadata or description
  const causeBreakdown = a.extra_data?.signal_title
    ? [
        {
          signal_name: String(a.extra_data.signal_title).slice(0, 80),
          weight: a.severity === "critical" || a.severity === "high" ? "Primary" as const : "Secondary" as const,
          details: a.description ?? "",
        },
      ]
    : a.extra_data?.categories
    ? (a.extra_data.categories as string[]).map((cat: string) => ({
        signal_name: `${cat} signal in ${a.city}`,
        weight: "Aggregated" as const,
        details: `Part of ${a.extra_data?.signal_count ?? 3}-signal cluster`,
      }))
    : a.city
    ? [{ signal_name: `Signal in ${a.city}`, weight: "Primary" as const, details: a.description ?? "" }]
    : [];

  // Generate recommended actions based on severity and category
  const actions = [];
  const impact = a.expected_impact_pct ?? 10;
  if (a.category === "surge") {
    actions.push(
      { category: "pricing" as const, action_text: `Adjust rates ${impact > 15 ? "+15%" : "+10%"} during peak period`, priority: 1 },
      { category: "staffing" as const, action_text: "Increase front desk and housekeeping by 2–3 staff", priority: 2 },
      { category: "inventory" as const, action_text: "Review overbooking thresholds and release held rooms 72h before", priority: 3 },
    );
  } else if (a.category === "weather_advisory") {
    actions.push(
      { category: "staffing" as const, action_text: "Prepare for potential cancellations — monitor booking trends", priority: 1 },
      { category: "supplies" as const, action_text: "Stock emergency supplies: backup power, water, and food", priority: 2 },
      { category: "guest_service" as const, action_text: "Proactively contact in-house guests about weather conditions", priority: 3 },
    );
  } else {
    actions.push(
      { category: "pricing" as const, action_text: `Increase rates by ${Math.min(impact + 5, 25).toFixed(0)}% for the event window`, priority: 1 },
      { category: "staffing" as const, action_text: "Add 1–2 additional staff during peak days", priority: 2 },
    );
  }

  // Build timing window from generated_at / expires_at
  const startDate = a.generated_at;
  const endDate = a.expires_at ?? new Date(Date.now() + 7 * 86400000).toISOString();
  const leadDays = Math.max(1, Math.round((new Date(endDate).getTime() - new Date(startDate).getTime()) / 86400000));

  return {
    spike_summary: a.title,
    confidence_level: confidenceLevel,
    confidence_pct: a.confidence_pct,
    confidence_reason: a.description ?? `Alert generated at ${new Date(a.generated_at).toLocaleDateString()}`,
    timing_window: {
      start: startDate,
      peak: startDate,
      end: endDate,
      lead_time_days: leadDays,
    },
    expected_occupancy_lift_pct: a.expected_impact_pct ?? 10,
    expected_occupancy_peak_pct: Math.min(100, (a.expected_impact_pct ?? 10) + 40),
    baseline_occupancy_pct: 62,
    cause_breakdown: causeBreakdown,
    recommended_actions: actions as SurgeAlert["recommended_actions"],
    explanation: a.description ?? "",
  };
}

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<SurgeAlert[]>([]);
  const [acknowledgedCount, setAcknowledgedCount] = useState(0);
  const [confidenceFilter, setConfidenceFilter] = useState("All");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [stats, setStats] = useState<AlertStats | null>(null);
  const [generating, setGenerating] = useState(false);

  const loadAlerts = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      // Primary: fetch from backend alerts API
      const response = await api.alerts.list({ page_size: 50 });
      if (response?.items?.length > 0) {
        const mapped: SurgeAlert[] = response.items.map(mapAlertToSurge);
        setAlerts(mapped);
        setAcknowledgedCount(
          response.items.filter((a: AlertItem) => a.is_acknowledged).length
        );
        setLoading(false);

        // Fetch stats in the background
        api.alerts.stats().then(setStats).catch(() => {});
        return;
      }
    } catch {
      // Fall through to forecast-based approach
    }

    // Fallback: try forecast API
    try {
      const response = await api.forecasts.list({ is_active: true });
      if (response?.items?.length > 0) {
        const mapped: SurgeAlert[] = response.items
          .filter((f: any) => !f.is_actioned)
          .map((f: any) => ({
            spike_summary: f.spike_summary,
            confidence_level: f.confidence_level,
            confidence_pct: f.confidence_pct,
            confidence_reason: `Based on signal analysis with ${f.confidence_pct}% confidence`,
            timing_window: {
              start: f.predicted_start,
              peak: f.predicted_peak || f.predicted_start,
              end: f.predicted_end,
              lead_time_days: f.lead_time_days,
            },
            expected_occupancy_lift_pct: f.expected_occupancy_lift_pct,
            expected_occupancy_peak_pct: f.expected_occupancy_peak_pct,
            baseline_occupancy_pct: f.baseline_occupancy_pct,
            cause_breakdown: [
              {
                signal_name: "Event-driven demand surge",
                weight: "Primary",
                details: `${f.expected_occupancy_lift_pct.toFixed(0)}% lift over baseline`,
              },
            ],
            recommended_actions: [
              { category: "pricing", action_text: `Adjust rates ${f.expected_occupancy_lift_pct > 15 ? "+15%" : "+10%"} during peak dates`, priority: 1 },
              { category: "staffing", action_text: "Increase front desk and housekeeping by 2–3 staff", priority: 2 },
              { category: "inventory", action_text: "Release overbooking buffer of 5%", priority: 3 },
            ],
            explanation: f.explanation || "",
          }));
        setAlerts(mapped);
        setAcknowledgedCount(response.items.filter((f: any) => f.is_actioned).length);
        setLoading(false);
        return;
      }
    } catch {
      // Fall through to demo data
    }

    // Final fallback: demo alerts
    setAlerts(DEMO_ALERTS);
    setAcknowledgedCount(1);
    setLoading(false);
  }, []);

  useEffect(() => {
    loadAlerts();
  }, [loadAlerts]);

  const handleGenerateAlerts = async () => {
    setGenerating(true);
    try {
      await api.alerts.generate();
      await loadAlerts();
    } catch {
      setError("Failed to generate alerts — check backend connection");
    } finally {
      setGenerating(false);
    }
  };

  const handleAcknowledge = async (alert: SurgeAlert, _index: number) => {
    // Optimistically remove by object reference (safer than index-based removal
    // when the confidence filter creates a subset of the full list)
    setAlerts((prev) => prev.filter((a) => a !== alert));
    setAcknowledgedCount((c) => c + 1);
  };

  const filtered = alerts.filter((a) => {
    if (confidenceFilter === "High")   return a.confidence_level === "high";
    if (confidenceFilter === "Medium") return a.confidence_level === "medium";
    if (confidenceFilter === "Low")    return a.confidence_level === "low";
    return true;
  });

  const highCount = alerts.filter((a) => a.confidence_level === "high").length;
  const medCount  = alerts.filter((a) => a.confidence_level === "medium").length;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Loader2 className="h-7 w-7 animate-spin text-brand-500" />
        <span className="ml-3 text-sm text-gray-500">Loading alerts…</span>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Alerts</h1>
          <p className="text-sm text-gray-400 mt-0.5">
            Unacknowledged demand surge alerts requiring attention
          </p>
        </div>
        <div className="flex items-center gap-3">
          <button
            onClick={handleGenerateAlerts}
            disabled={generating}
            className="btn btn-secondary text-sm"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${generating ? "animate-spin" : ""}`} />
            {generating ? "Generating…" : "Generate"}
          </button>
          <select
            id="alerts-confidence-filter"
            name="alerts-confidence-filter"
            value={confidenceFilter}
            onChange={(e) => setConfidenceFilter(e.target.value)}
            className="select text-sm"
          >
            <option value="All">All Confidence</option>
            <option value="High">High Confidence</option>
            <option value="Medium">Medium Confidence</option>
            <option value="Low">Low Confidence</option>
          </select>
        </div>
      </div>

      {/* Error banner */}
      {error && (
        <div className="rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700">
          {error}
        </div>
      )}

      {/* Summary cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="card p-5">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-red-50 p-3">
              <ShieldAlert className="h-5 w-5 text-red-500" />
            </div>
            <div>
              <p className="stat-label">{stats ? "Active Alerts" : "Pending Alerts"}</p>
              <p className="stat-value text-red-600">
                {stats ? stats.total_active : alerts.length}
              </p>
            </div>
          </div>
        </div>
        <div className="card p-5">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-amber-50 p-3">
              <Bell className="h-5 w-5 text-amber-500" />
            </div>
            <div>
              <p className="stat-label">High / Critical</p>
              <p className="stat-value text-amber-600">
                {stats
                  ? (stats.by_severity?.high ?? 0) + (stats.by_severity?.critical ?? 0)
                  : highCount}
              </p>
            </div>
          </div>
        </div>
        <div className="card p-5">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-green-50 p-3">
              <ShieldCheck className="h-5 w-5 text-green-500" />
            </div>
            <div>
              <p className="stat-label">
                {stats ? "Acknowledged Today" : "Acknowledged"}
              </p>
              <p className="stat-value text-green-600">
                {stats ? stats.acknowledged_today : acknowledgedCount}
              </p>
            </div>
          </div>
        </div>
      </div>

      {/* Alert list */}
      <div className="card p-6">
        <div className="flex items-center justify-between mb-5">
          <div className="flex items-center gap-2">
            <div className="h-2 w-2 rounded-full bg-red-500 animate-pulse" />
            <h3 className="text-base font-semibold text-gray-900">Active Alerts</h3>
            <span className="badge badge-high">{filtered.length}</span>
          </div>
          {medCount > 0 && (
            <p className="text-xs text-gray-400">
              {medCount} medium-confidence — verify before acting
            </p>
          )}
        </div>

        {filtered.length > 0 ? (
          <div className="space-y-3">
            {filtered.map((alert, i) => (
              <AlertCard
                key={i}
                alert={alert}
                onAcknowledge={() => handleAcknowledge(alert, i)}
              />
            ))}
          </div>
        ) : (
          <div className="py-16 text-center">
            <div className="mx-auto w-16 h-16 rounded-2xl bg-green-50 flex items-center justify-center mb-4">
              <CheckCircle className="h-8 w-8 text-green-400" />
            </div>
            <h3 className="text-base font-semibold text-gray-900">
              {confidenceFilter !== "All"
                ? `No ${confidenceFilter.toLowerCase()}-confidence alerts`
                : "All caught up!"}
            </h3>
            <p className="mt-1 text-sm text-gray-500">
              {alerts.length > 0
                ? "Try a different confidence filter or generate new alerts."
                : "No unacknowledged alerts at the moment. Click \"Generate\" to scan for new signals."}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

const DEMO_ALERTS: SurgeAlert[] = [
  {
    spike_summary: "Bengaluru forecast to see 55% occupancy surge Mar 14–18 driven by IPL match at Chinnaswamy Stadium",
    confidence_level: "high",
    confidence_pct: 87,
    confidence_reason: "IPL fixture confirmed, historical data consistent across 3 years",
    timing_window: { start: "2026-03-14T00:00:00Z", peak: "2026-03-16T00:00:00Z", end: "2026-03-18T00:00:00Z", lead_time_days: 12 },
    expected_occupancy_lift_pct: 55,
    expected_occupancy_peak_pct: 92,
    baseline_occupancy_pct: 62,
    cause_breakdown: [
      { signal_name: "IPL Match — RCB vs CSK at Chinnaswamy Stadium", weight: "Primary", details: "Mar 16 fixture, expected 35,000+ attendees, 65% from out of town" },
      { signal_name: "Ugadi Long Weekend", weight: "Secondary", details: "Mar 14–15 holiday boosting leisure travel" },
    ],
    recommended_actions: [
      { category: "pricing",   action_text: "Increase standard rooms by 25%, suites by 35% for Mar 14–18", priority: 1 },
      { category: "staffing",  action_text: "Add 4 front desk, 6 housekeeping, 2 concierge for peak days", priority: 2 },
      { category: "inventory", action_text: "Release 10% overbooking buffer for Mar 15–17", priority: 3 },
    ],
    explanation: "IPL 2026 match between RCB and CSK on March 16 is the primary driver. Historical data shows 55–65% occupancy lifts during IPL matches in Bengaluru. Ugadi extends the demand window.",
  },
  {
    spike_summary: "Mumbai expecting 40% occupancy increase Apr 8–12 driven by IPL home matches at Wankhede",
    confidence_level: "high",
    confidence_pct: 82,
    confidence_reason: "Confirmed IPL fixtures, strong historical pattern",
    timing_window: { start: "2026-04-08T00:00:00Z", peak: "2026-04-10T00:00:00Z", end: "2026-04-12T00:00:00Z", lead_time_days: 18 },
    expected_occupancy_lift_pct: 40,
    expected_occupancy_peak_pct: 85,
    baseline_occupancy_pct: 60,
    cause_breakdown: [
      { signal_name: "IPL Match — MI vs SRH at Wankhede Stadium", weight: "Primary", details: "Major rivalry match, capacity crowd expected" },
    ],
    recommended_actions: [
      { category: "pricing",  action_text: "Increase rates by 20% for Apr 8–12", priority: 1 },
      { category: "staffing", action_text: "Add 3 front desk, 4 housekeeping for match days", priority: 2 },
    ],
    explanation: "Back-to-back IPL home matches at Wankhede create sustained demand. MI home matches historically drive 35–45% occupancy lifts.",
  },
  {
    spike_summary: "Delhi hotels brace for 30% demand spike Mar 20–25 from India-Nordic summit delegates",
    confidence_level: "medium",
    confidence_pct: 68,
    confidence_reason: "Summit confirmed but delegate count unverified",
    timing_window: { start: "2026-03-20T00:00:00Z", peak: "2026-03-22T00:00:00Z", end: "2026-03-25T00:00:00Z", lead_time_days: 15 },
    expected_occupancy_lift_pct: 30,
    expected_occupancy_peak_pct: 78,
    baseline_occupancy_pct: 60,
    cause_breakdown: [
      { signal_name: "India-Nordic Summit at Bharat Mandapam", weight: "Primary", details: "Mar 21–23, expected 500+ delegates" },
    ],
    recommended_actions: [
      { category: "pricing",       action_text: "Moderate 15% increase for Mar 20–25", priority: 1 },
      { category: "guest_service", action_text: "Prepare welcome materials in Nordic languages", priority: 2 },
    ],
    explanation: "India-Nordic Summit at Bharat Mandapam. Delegate accommodation plans not yet finalized, lowering confidence.",
  },
];
