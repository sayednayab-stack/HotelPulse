"use client";

import { useState, useEffect, useCallback } from "react";
import { AlertCard } from "@/components/dashboard/AlertCard";
import { ForecastTimeline } from "@/components/dashboard/ForecastTimeline";
import { api } from "@/lib/api-client";
import { SurgeAlert, Forecast, TimeseriesPoint } from "@/types";
import { TrendingUp, Filter, Calendar, RefreshCw, Loader2 } from "lucide-react";
import { useToast } from "@/lib/toast-context";

export default function ForecastsPage() {
  const { addToast } = useToast();
  const [horizon, setHorizon] = useState("Next 30 days");
  const [confidenceFilter, setConfidenceFilter] = useState("All Alerts");
  const [alerts, setAlerts] = useState<SurgeAlert[]>([]);
  const [timeseries, setTimeseries] = useState<TimeseriesPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [summaryCounts, setSummaryCounts] = useState({
    active: 0,
    high: 0,
    leadTime: "--",
    actionRate: "--",
  });

  const loadForecasts = useCallback(async () => {
    setLoading(true);

    try {
      // Try to list forecasts from API
      const response = await api.forecasts.list({ is_active: true });

      if (response?.items?.length > 0) {
        const forecastAlerts: SurgeAlert[] = response.items.map(
          (f: Forecast) =>
            ({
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
                  details: `Forecast predicts ${(f.expected_occupancy_lift_pct ?? 0).toFixed(0)}% lift over baseline`,
                },
              ],
              recommended_actions: [
                {
                  category: "pricing",
                  action_text: `Adjust rates ${(f.expected_occupancy_lift_pct ?? 0) > 15 ? "+15%" : "+10%"} during peak dates`,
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
            }) as SurgeAlert
        );

        setAlerts(forecastAlerts);
        setTimeseries(generateDemoTimeseries(forecastAlerts));

        setSummaryCounts({
          active: response.items.length,
          high: response.items.filter(
            (f: Forecast) => f.confidence_level === "high"
          ).length,
          leadTime: `${Math.round(
            response.items.reduce(
              (s: number, f: Forecast) => s + f.lead_time_days,
              0
            ) / response.items.length
          )} days`,
          actionRate: response.items.some((f: Forecast) => f.is_actioned)
            ? `${Math.round(
                (response.items.filter((f: Forecast) => f.is_actioned).length /
                  response.items.length) *
                  100
              )}%`
            : "0%",
        });
        setLoading(false);
        return; // <-- early return, skip demo data
      }
    } catch {
      // API unavailable or error — fall through to demo data below
    }

    // If we get here: API returned no forecasts OR API is unreachable.
    // Show demo data so the user can interact with the UI.
    const demoAlerts = generateDemoAlerts(5);
    setAlerts(demoAlerts);
    setSummaryCounts({
      active: 2,
      high: 1,
      leadTime: "14 days",
      actionRate: "N/A",
    });
    setTimeseries(generateDemoTimeseries(demoAlerts));
    setLoading(false);
  }, []);

  useEffect(() => {
    loadForecasts();
  }, [loadForecasts]);

  async function handleGenerateForecast() {
    setGenerating(true);
    try {
      // Try to load properties from the backend
      const props = await api.properties.list();
      if (props && props.length > 0) {
        await api.properties.generateForecast(props[0].id);
        addToast({ title: "Forecast generated", description: `ML pipeline ran for ${props[0].name}`, variant: "success" });
        await loadForecasts();
      } else {
        // No properties — show demo/fallback data
        addToast({ title: "Demo mode", description: "Showing sample forecasts. Add a property via the API to get real predictions.", variant: "info" });
        await loadForecasts();
      }
    } catch {
      addToast({ title: "Forecast generation failed", description: "Backend unavailable — showing sample data", variant: "error" });
      await loadForecasts();
    } finally {
      setGenerating(false);
    }
  }

  // Filter alerts based on confidence
  const filteredAlerts = alerts.filter((a) => {
    if (confidenceFilter === "High Confidence") return a.confidence_level === "high";
    if (confidenceFilter === "Medium Confidence") return a.confidence_level === "medium";
    if (confidenceFilter === "Low Confidence") return a.confidence_level === "low";
    return true;
  });

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <Loader2 className="h-8 w-8 animate-spin text-brand-600" />
        <span className="ml-3 text-gray-500">Loading forecasts...</span>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Forecasts</h1>
          <p className="text-sm text-gray-500 mt-1">
            View and manage demand surge predictions across your properties
          </p>
        </div>
        <div className="flex items-center gap-3">
          <select
            id="forecast-horizon"
            name="forecast-horizon"
            value={horizon}
            onChange={(e) => setHorizon(e.target.value)}
            className="rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-700 bg-white"
          >
            <option value="Next 7 days">Next 7 days</option>
            <option value="Next 14 days">Next 14 days</option>
            <option value="Next 30 days">Next 30 days</option>
            <option value="Next 60 days">Next 60 days</option>
          </select>
          <button
            onClick={handleGenerateForecast}
            disabled={generating}
            className="flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 transition-colors disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${generating ? 'animate-spin' : ''}`} />
            {generating ? 'Generating...' : 'Generate Forecast'}
          </button>
        </div>
      </div>

      {/* Summary Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="card p-4">
          <p className="stat-label">Active Forecasts</p>
          <p className="stat-value text-brand-600">{summaryCounts.active}</p>
        </div>
        <div className="card p-4">
          <p className="stat-label">High Confidence</p>
          <p className="stat-value text-green-600">{summaryCounts.high}</p>
        </div>
        <div className="card p-4">
          <p className="stat-label">Avg Lead Time</p>
          <p className="stat-value text-gray-900">{summaryCounts.leadTime}</p>
        </div>
        <div className="card p-4">
          <p className="stat-label">Action Rate</p>
          <p className="stat-value text-gray-900">{summaryCounts.actionRate}</p>
        </div>
      </div>

      {/* Forecast Timeline */}
      <div className="card p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">
          {horizon} Occupancy Forecast
        </h3>
        <ForecastTimeline data={timeseries} />
      </div>

      {/* Surge Alerts */}
      <div className="card p-6">
        <div className="flex items-center justify-between mb-4">
          <div>
            <h3 className="text-lg font-semibold text-gray-900">
              Demand Surge Alerts
            </h3>
            <p className="text-xs text-gray-500 mt-0.5">
              {filteredAlerts.length} alert
              {filteredAlerts.length !== 1 ? "s" : ""}
              {confidenceFilter !== "All Alerts"
                ? ` (${confidenceFilter.toLowerCase()})`
                : ""}
            </p>
          </div>
          <div className="flex items-center gap-2">
            <RefreshCw className="h-4 w-4 text-gray-400" />
            <select
              id="forecast-confidence-filter"
              name="forecast-confidence-filter"
              value={confidenceFilter}
              onChange={(e) => setConfidenceFilter(e.target.value)}
              className="text-sm border border-gray-200 rounded-lg px-2 py-1 bg-white"
            >
              <option value="All Alerts">All Alerts</option>
              <option value="High Confidence">High Confidence</option>
              <option value="Medium Confidence">Medium Confidence</option>
              <option value="Low Confidence">Low Confidence</option>
            </select>
          </div>
        </div>

        {filteredAlerts.length > 0 ? (
          <div className="space-y-3">
            {filteredAlerts.map((alert, i) => (
              <AlertCard
                key={i}
                alert={alert}
                onAcknowledge={() => {
                  const updated = [...alerts];
                  updated.splice(alerts.indexOf(alert), 1);
                  setAlerts(updated);
                }}
              />
            ))}
          </div>
        ) : (
          <div className="py-12 text-center">
            <Calendar className="mx-auto h-12 w-12 text-gray-300" />
            <h3 className="mt-4 text-sm font-medium text-gray-900">
              {confidenceFilter !== "All Alerts"
                ? `No ${confidenceFilter.toLowerCase()} alerts`
                : "No surge alerts yet"}
            </h3>
            <p className="mt-1 text-sm text-gray-500">
              {alerts.length > 0
                ? "Try changing the confidence filter to see all alerts."
                : "Generate a forecast or poll signal sources to see alerts here."}
            </p>
            <button
              onClick={handleGenerateForecast}
              disabled={generating}
              className="mt-4 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 transition-colors disabled:opacity-50"
            >
              {generating ? 'Generating...' : 'Generate Forecast'}
            </button>
          </div>
        )}
      </div>
    </div>
  );
}

/** Generate demo timeseries data so the forecast chart shows meaningful content */
function generateDemoTimeseries(alerts: SurgeAlert[]): TimeseriesPoint[] {
  const today = new Date();
  const avgLift = alerts.length > 0
    ? alerts.reduce((s, a) => s + (a.expected_occupancy_lift_pct ?? 30), 0) / alerts.length
    : 30;
  const baseline = alerts.length > 0
    ? Math.round(alerts.reduce((s, a) => s + (a.baseline_occupancy_pct ?? 62), 0) / alerts.length)
    : 62;

  return Array.from({ length: 30 }, (_, i) => {
    const date = new Date(today);
    date.setDate(today.getDate() + i);
    const waveBase = baseline + Math.sin(i * 0.35) * 5;
    const surge = i >= 10 && i <= 16
      ? avgLift * (0.6 + Math.sin((i - 10) * 0.8) * 0.4)
      : 0;
    const occ = Math.min(98, Math.max(30, waveBase + surge));
    return {
      date: date.toISOString(),
      predicted_occupancy: occ,
      lower_bound: Math.max(0, occ - 8),
      upper_bound: Math.min(100, occ + 8),
    };
  });
}

/** Generate demo alerts for when the API is unavailable */
function generateDemoAlerts(count: number): SurgeAlert[] {
  const demos: SurgeAlert[] = [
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
        {
          signal_name: "Bengaluru Tech Summit",
          weight: "Contributing factor",
          details: "Mar 17-18 corporate event adding business travel demand",
        },
      ],
      recommended_actions: [
        {
          category: "pricing",
          action_text: "Increase standard rooms by 25%, suites by 35% for Mar 14-18",
          priority: 1,
        },
        {
          category: "staffing",
          action_text: "Add 4 front desk, 6 housekeeping, 2 concierge staff for peak days",
          priority: 2,
        },
        {
          category: "inventory",
          action_text: "Release 10% overbooking buffer for Mar 15-17, restrict to 3-night minimum",
          priority: 3,
        },
        {
          category: "supplies",
          action_text: "Pre-order 30% extra breakfast supplies, 50% extra toiletries",
          priority: 4,
        },
        {
          category: "guest_service",
          action_text: "Offer early check-in at 50% surcharge, prepare IPL welcome packs",
          priority: 5,
        },
      ],
      explanation:
        "This surge is driven primarily by the IPL 2026 match between RCB and CSK at M. Chinnaswamy Stadium on March 16. Historical data shows an average 55-65% occupancy lift during IPL matches in Bengaluru. The Ugadi long weekend (Mar 14-15) extends the demand window, while the Bengaluru Tech Summit on Mar 17-18 sustains business travel demand through the end of the surge period.",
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
        {
          signal_name: "IPL Match — MI vs KKR at Wankhede Stadium",
          weight: "Contributing factor",
          details: "Apr 8 fixture, back-to-back home matches extending demand window",
        },
      ],
      recommended_actions: [
        {
          category: "pricing",
          action_text: "Increase rates by 20% for Apr 8-12, premium suites by 30%",
          priority: 1,
        },
        {
          category: "staffing",
          action_text: "Add 3 front desk, 4 housekeeping staff for match days",
          priority: 2,
        },
        {
          category: "inventory",
          action_text: "Block 15% inventory for match-day bookings with 2-night minimum",
          priority: 3,
        },
        {
          category: "guest_service",
          action_text: "Arrange shuttle service to Wankhede Stadium",
          priority: 4,
        },
      ],
      explanation:
        "Back-to-back IPL home matches at Wankhede Stadium on Apr 8 (MI vs KKR) and Apr 10 (MI vs SRH) create a sustained demand period. Historically, MI home matches drive 35-45% occupancy lifts in nearby properties.",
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
        {
          category: "pricing",
          action_text: "Moderate 15% increase for Mar 20-25, focus on premium rooms",
          priority: 1,
        },
        {
          category: "staffing",
          action_text: "Add 2 front desk, prepare for early check-in requests",
          priority: 2,
        },
        {
          category: "guest_service",
          action_text: "Prepare welcome materials in Nordic languages",
          priority: 3,
        },
      ],
      explanation:
        "The India-Nordic Summit at Bharat Mandapam brings government delegations and business leaders from Nordic countries. While confirmed, delegate accommodation plans are not yet finalized which lowers confidence.",
    },
  ];

  return demos.slice(0, count);
}
