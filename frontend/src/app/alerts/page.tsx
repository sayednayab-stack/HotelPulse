"use client";

import { useState, useEffect } from "react";
import { AlertCard } from "@/components/dashboard/AlertCard";
import { api } from "@/lib/api-client";
import { SurgeAlert, Forecast } from "@/types";
import { Bell, Filter, CheckCircle, Loader2 } from "lucide-react";

export default function AlertsPage() {
  const [alerts, setAlerts] = useState<SurgeAlert[]>([]);
  const [acknowledgedCount, setAcknowledgedCount] = useState(0);
  const [confidenceFilter, setConfidenceFilter] = useState("All");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadAlerts() {
      setLoading(true);
      try {
        const response = await api.forecasts.list({ is_active: true });
        if (response?.items?.length > 0) {
          const mapped: SurgeAlert[] = response.items
            .filter((f: Forecast) => !f.is_actioned)
            .map((f: Forecast) => ({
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
                  weight: "Primary driver",
                  details: `Forecast predicts ${f.expected_occupancy_lift_pct.toFixed(0)}% lift over baseline`,
                },
              ],
              recommended_actions: [
                {
                  category: "pricing",
                  action_text: `Adjust rates ${f.expected_occupancy_lift_pct > 15 ? "+15%" : "+10%"} during peak dates`,
                  priority: 1,
                },
                {
                  category: "staffing",
                  action_text: "Increase front desk and housekeeping shifts by 2-3 staff",
                  priority: 2,
                },
                {
                  category: "inventory",
                  action_text: "Release overbooking buffer of 5%",
                  priority: 3,
                },
              ],
              explanation: f.explanation || "",
            }));
          setAlerts(mapped);
          setAcknowledgedCount(
            response.items.filter((f: Forecast) => f.is_actioned).length
          );
          setLoading(false);
          return;
        }
      } catch {
        // fall through to demo data
      }

      setAlerts(DEMO_ALERTS);
      setAcknowledgedCount(1);
      setLoading(false);
    }

    loadAlerts();
  }, []);

  const filtered = alerts.filter((a) => {
    if (confidenceFilter === "High") return a.confidence_level === "high";
    if (confidenceFilter === "Medium") return a.confidence_level === "medium";
    if (confidenceFilter === "Low") return a.confidence_level === "low";
    return true;
  });

  function handleAcknowledge(alert: SurgeAlert) {
    setAlerts((prev) => prev.filter((a) => a !== alert));
    setAcknowledgedCount((c) => c + 1);
  }

  const highCount = alerts.filter((a) => a.confidence_level === "high").length;
  const medCount = alerts.filter((a) => a.confidence_level === "medium").length;

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Loader2 className="h-8 w-8 animate-spin text-brand-600" />
        <span className="ml-3 text-gray-500">Loading alerts...</span>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Alerts</h1>
          <p className="text-sm text-gray-500 mt-1">
            Unacknowledged demand surge alerts requiring your attention
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Filter className="h-4 w-4 text-gray-400" />
          <select
            value={confidenceFilter}
            onChange={(e) => setConfidenceFilter(e.target.value)}
            className="rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-700 bg-white"
          >
            <option value="All">All Confidence</option>
            <option value="High">High Confidence</option>
            <option value="Medium">Medium Confidence</option>
            <option value="Low">Low Confidence</option>
          </select>
        </div>
      </div>

      {/* Summary row */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="card p-4">
          <p className="stat-label">Pending Alerts</p>
          <p className="stat-value text-red-600">{alerts.length}</p>
        </div>
        <div className="card p-4">
          <p className="stat-label">High Confidence</p>
          <p className="stat-value text-green-600">{highCount}</p>
        </div>
        <div className="card p-4 flex items-center gap-3">
          <CheckCircle className="h-8 w-8 text-brand-400 shrink-0" />
          <div>
            <p className="stat-label">Acknowledged</p>
            <p className="stat-value text-brand-600">{acknowledgedCount}</p>
          </div>
        </div>
      </div>

      {/* Alert list */}
      <div className="card p-6">
        <div className="flex items-center gap-2 mb-4">
          <Bell className="h-5 w-5 text-red-500" />
          <h3 className="text-lg font-semibold text-gray-900">
            Active Alerts
          </h3>
          {medCount > 0 && (
            <span className="ml-auto text-xs text-gray-500">
              {medCount} medium-confidence alert{medCount !== 1 ? "s" : ""} — verify before acting
            </span>
          )}
        </div>

        {filtered.length > 0 ? (
          <div className="space-y-3">
            {filtered.map((alert, i) => (
              <AlertCard
                key={i}
                alert={alert}
                onAcknowledge={() => handleAcknowledge(alert)}
              />
            ))}
          </div>
        ) : (
          <div className="py-16 text-center">
            <CheckCircle className="mx-auto h-12 w-12 text-green-400" />
            <h3 className="mt-4 text-sm font-medium text-gray-900">
              {confidenceFilter !== "All"
                ? `No ${confidenceFilter.toLowerCase()}-confidence alerts`
                : "All caught up!"}
            </h3>
            <p className="mt-1 text-sm text-gray-500">
              {alerts.length > 0
                ? "Try a different confidence filter."
                : "No unacknowledged alerts at the moment."}
            </p>
          </div>
        )}
      </div>
    </div>
  );
}

const DEMO_ALERTS: SurgeAlert[] = [
  {
    spike_summary:
      "Bengaluru forecast to see 55% occupancy surge Mar 14–18 driven by IPL match at Chinnaswamy Stadium",
    confidence_level: "high",
    confidence_pct: 87,
    confidence_reason: "IPL fixture confirmed, historical data consistent across 3 years",
    timing_window: {
      start: "2026-03-14T00:00:00Z",
      peak: "2026-03-16T00:00:00Z",
      end: "2026-03-18T00:00:00Z",
      lead_time_days: 12,
    },
    expected_occupancy_lift_pct: 55,
    expected_occupancy_peak_pct: 92,
    baseline_occupancy_pct: 62,
    cause_breakdown: [
      {
        signal_name: "IPL Match — RCB vs CSK at Chinnaswamy Stadium",
        weight: "Primary driver",
        details: "Mar 16 fixture, expected 35,000+ attendees, 65% from out of town",
      },
      {
        signal_name: "Ugadi Long Weekend",
        weight: "Secondary driver",
        details: "Mar 14-15 holiday boosting leisure travel",
      },
    ],
    recommended_actions: [
      { category: "pricing", action_text: "Increase standard rooms by 25%, suites by 35% for Mar 14-18", priority: 1 },
      { category: "staffing", action_text: "Add 4 front desk, 6 housekeeping, 2 concierge staff for peak days", priority: 2 },
      { category: "inventory", action_text: "Release 10% overbooking buffer for Mar 15-17", priority: 3 },
    ],
    explanation:
      "This surge is driven primarily by the IPL 2026 match between RCB and CSK at M. Chinnaswamy Stadium on March 16. The Ugadi long weekend extends the demand window into the preceding days.",
  },
  {
    spike_summary:
      "Mumbai expecting 40% occupancy increase Apr 8-12 driven by IPL home matches at Wankhede",
    confidence_level: "high",
    confidence_pct: 82,
    confidence_reason: "Confirmed IPL fixtures, strong historical pattern",
    timing_window: {
      start: "2026-04-08T00:00:00Z",
      peak: "2026-04-10T00:00:00Z",
      end: "2026-04-12T00:00:00Z",
      lead_time_days: 18,
    },
    expected_occupancy_lift_pct: 40,
    expected_occupancy_peak_pct: 85,
    baseline_occupancy_pct: 60,
    cause_breakdown: [
      {
        signal_name: "IPL Match — MI vs SRH at Wankhede Stadium",
        weight: "Primary driver",
        details: "Apr 10 fixture, major rivalry match expected to draw capacity crowd",
      },
    ],
    recommended_actions: [
      { category: "pricing", action_text: "Increase rates by 20% for Apr 8-12", priority: 1 },
      { category: "staffing", action_text: "Add 3 front desk, 4 housekeeping staff for match days", priority: 2 },
    ],
    explanation:
      "Back-to-back IPL home matches at Wankhede Stadium create a sustained demand period. Historically MI home matches drive 35-45% occupancy lifts in nearby properties.",
  },
  {
    spike_summary:
      "Delhi hotels brace for 30% demand spike Mar 20-25 from India-Nordic summit delegates",
    confidence_level: "medium",
    confidence_pct: 68,
    confidence_reason: "Summit confirmed but delegate count and hotel allocation unverified",
    timing_window: {
      start: "2026-03-20T00:00:00Z",
      peak: "2026-03-22T00:00:00Z",
      end: "2026-03-25T00:00:00Z",
      lead_time_days: 15,
    },
    expected_occupancy_lift_pct: 30,
    expected_occupancy_peak_pct: 78,
    baseline_occupancy_pct: 60,
    cause_breakdown: [
      {
        signal_name: "India-Nordic Summit at Bharat Mandapam",
        weight: "Primary driver",
        details: "Mar 21-23, expected 500+ delegates requiring hotel accommodation",
      },
    ],
    recommended_actions: [
      { category: "pricing", action_text: "Moderate 15% increase for Mar 20-25", priority: 1 },
      { category: "guest_service", action_text: "Prepare welcome materials in Nordic languages", priority: 2 },
    ],
    explanation:
      "The India-Nordic Summit at Bharat Mandapam brings government delegations and business leaders. Delegate accommodation plans are not yet finalized which lowers confidence.",
  },
];
