"use client";

import { useState, useEffect } from "react";
import { AlertCard } from "@/components/dashboard/AlertCard";
import { ForecastTimeline } from "@/components/dashboard/ForecastTimeline";
import { SignalFeed } from "@/components/dashboard/SignalFeed";
import { ActionPanel } from "@/components/dashboard/ActionPanel";
import { api } from "@/lib/api-client";
import { TimeseriesPoint } from "@/types";
import {
  TrendingUp,
  Radio,
  Building2,
  AlertTriangle,
  ArrowUpRight,
  ArrowDownRight,
  Minus,
  ChevronRight,
  Sparkles,
} from "lucide-react";

function generateDemoForecast(): TimeseriesPoint[] {
  const today = new Date();
  return Array.from({ length: 30 }, (_, i) => {
    const date = new Date(today);
    date.setDate(today.getDate() + i);
    const base = 60 + Math.sin(i * 0.4) * 6;
    const surge = i >= 10 && i <= 16 ? 22 + Math.sin((i - 10) * 0.9) * 8 : 0;
    const noise = (Math.random() - 0.5) * 3;
    const occ = Math.min(98, Math.max(30, base + surge + noise));
    return {
      date: date.toISOString(),
      predicted_occupancy: occ,
      lower_bound: Math.max(0, occ - 7),
      upper_bound: Math.min(100, occ + 7),
    };
  });
}

export default function DashboardPage() {
  const [forecastData] = useState<TimeseriesPoint[]>(generateDemoForecast());
  const [loading, setLoading] = useState(true);
  const [selectedCity, setSelectedCity] = useState("Bengaluru");

  useEffect(() => {
    async function loadDashboard() {
      try {
        await api.analytics.overview().catch(() => null);
      } catch {
        // ignore
      } finally {
        setLoading(false);
      }
    }
    loadDashboard();
  }, []);

  if (loading) {
    return (
      <div className="space-y-6 animate-fade-in">
        <div className="card overflow-hidden">
          <div className="h-40 shimmer" />
          <div className="grid grid-cols-4 gap-4 p-6">
            {[...Array(4)].map((_, i) => (
              <div key={i} className="h-20 rounded-lg shimmer" />
            ))}
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Hero Banner */}
      <div className="card overflow-hidden">
        <div className="relative overflow-hidden px-6 py-7 bg-gradient-to-br from-brand-800 via-brand-700 to-pulse-600">
          {/* Background decoration */}
          <div className="absolute inset-0 opacity-10">
            <div className="absolute top-0 right-0 w-64 h-64 rounded-full bg-white blur-3xl -translate-y-1/2 translate-x-1/4" />
            <div className="absolute bottom-0 left-1/3 w-48 h-48 rounded-full bg-pulse-300 blur-3xl translate-y-1/2" />
          </div>
          <div className="relative z-10">
            <div className="flex items-center gap-2 mb-2">
              <Sparkles className="h-4 w-4 text-pulse-300" />
              <span className="text-xs font-semibold text-pulse-200 uppercase tracking-widest">AI-Powered Platform</span>
            </div>
            <h1 className="text-2xl font-bold text-white">Welcome to HotelPulse</h1>
            <p className="mt-1.5 text-brand-200 max-w-xl text-sm leading-relaxed">
              Forecast booking surges before they happen. Monitor demand signals,
              get actionable alerts, and prepare your property for peak periods.
            </p>
          </div>
        </div>

        {/* Quick Stats */}
        <div className="grid grid-cols-2 gap-0 sm:grid-cols-4 divide-x divide-y sm:divide-y-0 divide-gray-100">
          <QuickStat
            icon={Building2}
            label="Properties"
            value="0"
            subtext="Add your first"
            trend="neutral"
            iconColor="text-brand-600"
            iconBg="bg-brand-50"
          />
          <QuickStat
            icon={TrendingUp}
            label="Active Forecasts"
            value="3"
            subtext="Demo data"
            trend="up"
            iconColor="text-green-600"
            iconBg="bg-green-50"
          />
          <QuickStat
            icon={Radio}
            label="Signal Sources"
            value="5"
            subtext="All operational"
            trend="neutral"
            iconColor="text-pulse-600"
            iconBg="bg-pulse-50"
          />
          <QuickStat
            icon={AlertTriangle}
            label="Surge Alerts"
            value="2"
            subtext="Needs attention"
            trend="up"
            iconColor="text-red-500"
            iconBg="bg-red-50"
          />
        </div>
      </div>

      {/* Main Dashboard Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Left Column */}
        <div className="lg:col-span-2 space-y-6">
          {/* Forecast Timeline */}
          <div className="card p-6">
            <div className="flex items-center justify-between mb-5">
              <div>
                <h3 className="text-base font-semibold text-gray-900">30-Day Occupancy Forecast</h3>
                <p className="text-xs text-gray-400 mt-0.5">Predicted demand with confidence band</p>
              </div>
              <select
                value={selectedCity}
                onChange={(e) => setSelectedCity(e.target.value)}
                className="select text-xs py-1.5"
              >
                <option>Bengaluru</option>
                <option>Mumbai</option>
                <option>Delhi</option>
                <option>Jaipur</option>
                <option>Goa</option>
              </select>
            </div>
            <ForecastTimeline data={forecastData} baseline={62} />
          </div>

          {/* Surge Alerts */}
          <div className="card p-6">
            <div className="flex items-center justify-between mb-4">
              <div>
                <h3 className="text-base font-semibold text-gray-900">Demand Surge Alerts</h3>
                <p className="text-xs text-gray-400 mt-0.5">Upcoming high-demand periods</p>
              </div>
              <a href="/forecasts" className="flex items-center gap-1 text-xs font-medium text-brand-600 hover:text-brand-700">
                View all <ChevronRight className="h-3.5 w-3.5" />
              </a>
            </div>
            <div className="space-y-3">
              <AlertCard
                alert={{
                  spike_summary: "Bengaluru forecast to see 55% occupancy surge Mar 14–18 driven by IPL match at Chinnaswamy Stadium",
                  confidence_level: "high",
                  confidence_pct: 87,
                  confidence_reason: "IPL fixture confirmed, historical data consistent",
                  timing_window: { start: "2026-03-14T00:00:00Z", peak: "2026-03-16T00:00:00Z", end: "2026-03-18T00:00:00Z", lead_time_days: 12 },
                  expected_occupancy_lift_pct: 55,
                  expected_occupancy_peak_pct: 92,
                  baseline_occupancy_pct: 62,
                  cause_breakdown: [
                    { signal_name: "IPL Match — RCB vs CSK at Chinnaswamy", weight: "Primary", details: "35,000+ attendees, 65% out-of-town" },
                    { signal_name: "Ugadi Long Weekend", weight: "Secondary", details: "Mar 14–15 holiday boosting leisure travel" },
                  ],
                  recommended_actions: [
                    { category: "pricing", action_text: "Increase standard rooms by 25%, suites by 35% for Mar 14–18", priority: 1 },
                    { category: "staffing", action_text: "Add 4 front desk, 6 housekeeping, 2 concierge for peak days", priority: 2 },
                    { category: "inventory", action_text: "Release 10% overbooking buffer for Mar 15–17", priority: 3 },
                  ],
                  explanation: "IPL 2026 match between RCB and CSK on March 16 is the primary driver. Historical data shows 55–65% occupancy lifts during IPL matches in Bengaluru. Ugadi extends the demand window.",
                }}
              />
              <AlertCard
                alert={{
                  spike_summary: "Mumbai expecting 40% occupancy increase Apr 8–12 driven by IPL home matches at Wankhede",
                  confidence_level: "medium",
                  confidence_pct: 72,
                  confidence_reason: "Confirmed IPL fixtures, strong historical pattern",
                  timing_window: { start: "2026-04-08T00:00:00Z", peak: "2026-04-10T00:00:00Z", end: "2026-04-12T00:00:00Z", lead_time_days: 18 },
                  expected_occupancy_lift_pct: 40,
                  expected_occupancy_peak_pct: 85,
                  baseline_occupancy_pct: 60,
                  cause_breakdown: [
                    { signal_name: "IPL Match — MI vs SRH at Wankhede", weight: "Primary", details: "Major rivalry match, capacity crowd expected" },
                  ],
                  recommended_actions: [
                    { category: "pricing", action_text: "Increase rates by 20% for Apr 8–12", priority: 1 },
                    { category: "staffing", action_text: "Add 3 front desk, 4 housekeeping for match days", priority: 2 },
                  ],
                  explanation: "Back-to-back IPL home matches at Wankhede create sustained demand. MI home matches historically drive 35–45% occupancy lifts.",
                }}
              />
            </div>
          </div>
        </div>

        {/* Right Column */}
        <div className="space-y-6">
          {/* Signal Sources */}
          <div className="card p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-semibold text-gray-900">Signal Sources</h3>
              <a href="/signals" className="text-xs font-medium text-brand-600 hover:text-brand-700 flex items-center gap-1">
                Manage <ChevronRight className="h-3.5 w-3.5" />
              </a>
            </div>
            <SignalFeed signals={[]} />
          </div>

          {/* Quick Actions */}
          <div className="card p-5">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-base font-semibold text-gray-900">Pending Actions</h3>
              <span className="badge badge-info">Demo</span>
            </div>
            <ActionPanel
              actions={[
                { category: "pricing", action_text: "Increase rates +25% for Mar 14–18 IPL surge window", priority: 1 },
                { category: "staffing", action_text: "Schedule 4 extra front desk staff for peak days", priority: 2 },
                { category: "inventory", action_text: "Release 10% overbooking buffer for Mar 15–17", priority: 3 },
                { category: "supplies", action_text: "Pre-order 30% extra breakfast supplies", priority: 4 },
              ]}
            />
          </div>
        </div>
      </div>

      {/* Getting Started */}
      <div className="card p-6">
        <div className="flex items-center justify-between mb-4">
          <h3 className="text-base font-semibold text-gray-900">Get Started in 3 Steps</h3>
          <span className="badge badge-info">Setup Guide</span>
        </div>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <StepCard step={1} title="Add a Property" description="Register your hotel with room count, location, and pricing details." action="Add Property" href="/properties" color="from-brand-500 to-brand-600" />
          <StepCard step={2} title="Poll Signal Sources" description="Fetch demand signals from sports, festivals, news, weather, and social media." action="Poll Signals" href="/signals" color="from-pulse-500 to-pulse-600" />
          <StepCard step={3} title="Generate Forecasts" description="Run the ML pipeline to generate occupancy predictions and surge alerts." action="View Forecasts" href="/forecasts" color="from-purple-500 to-purple-600" />
        </div>
      </div>
    </div>
  );
}

function QuickStat({
  icon: Icon,
  label,
  value,
  subtext,
  trend,
  iconColor,
  iconBg,
}: {
  icon: any;
  label: string;
  value: string;
  subtext: string;
  trend: "up" | "down" | "neutral";
  iconColor: string;
  iconBg: string;
}) {
  const TrendIcon = trend === "up" ? ArrowUpRight : trend === "down" ? ArrowDownRight : Minus;
  const trendColor = trend === "up" ? "text-green-500" : trend === "down" ? "text-red-500" : "text-gray-400";

  return (
    <div className="flex items-center gap-4 p-5 hover:bg-gray-50 transition-colors">
      <div className={`rounded-xl ${iconBg} p-3 flex-shrink-0`}>
        <Icon className={`h-5 w-5 ${iconColor}`} />
      </div>
      <div className="min-w-0">
        <p className="text-xs font-medium text-gray-500">{label}</p>
        <div className="flex items-center gap-1.5">
          <p className="text-2xl font-bold text-gray-900 leading-tight">{value}</p>
          <TrendIcon className={`h-4 w-4 ${trendColor}`} />
        </div>
        <p className="text-[11px] text-gray-400 truncate">{subtext}</p>
      </div>
    </div>
  );
}

function StepCard({
  step, title, description, action, href, color,
}: {
  step: number; title: string; description: string; action: string; href: string; color: string;
}) {
  return (
    <a
      href={href}
      className="group relative rounded-xl border border-gray-200 p-5 hover:border-gray-300 hover:shadow-card-md transition-all duration-200 overflow-hidden"
    >
      <div className="absolute top-0 right-0 w-24 h-24 rounded-full bg-gradient-to-br opacity-5 group-hover:opacity-10 transition-opacity -translate-y-8 translate-x-8" />
      <div className={`flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br ${color} text-sm font-bold text-white mb-3 shadow-sm`}>
        {step}
      </div>
      <h4 className="font-semibold text-gray-900 group-hover:text-brand-700 transition-colors text-sm">{title}</h4>
      <p className="mt-1 text-xs text-gray-500 leading-relaxed">{description}</p>
      <span className="mt-3 inline-flex items-center gap-1 text-xs font-semibold text-brand-600 group-hover:text-brand-700">
        {action} <ChevronRight className="h-3.5 w-3.5" />
      </span>
    </a>
  );
}
