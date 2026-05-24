"use client";

import { useState, useEffect } from "react";
import { AlertCard } from "@/components/dashboard/AlertCard";
import { ForecastTimeline } from "@/components/dashboard/ForecastTimeline";
import { SignalFeed } from "@/components/dashboard/SignalFeed";
import { ActionPanel } from "@/components/dashboard/ActionPanel";
import { api } from "@/lib/api-client";
import { DashboardData } from "@/types";
import { TrendingUp, Radio, Building2, AlertTriangle } from "lucide-react";

export default function DashboardPage() {
  const [data, setData] = useState<DashboardData | null>(null);
  const [loading, setLoading] = useState(true);
  const [selectedCity, setSelectedCity] = useState("Bengaluru");

  useEffect(() => {
    async function loadDashboard() {
      try {
        // Attempt to load from API, falling back to demo data
        const overview = await api.analytics.overview().catch(() => null);
        setData(null); // Will show empty state until a property is added
      } catch {
        // API not available — show empty state
      } finally {
        setLoading(false);
      }
    }
    loadDashboard();
  }, []);

  if (loading) {
    return (
      <div className="flex items-center justify-center h-96">
        <div className="animate-pulse text-gray-400">Loading HotelPulse...</div>
      </div>
    );
  }

  return (
    <div className="space-y-6">
      {/* Welcome Banner */}
      <div className="card overflow-hidden">
        <div className="bg-gradient-to-r from-brand-600 to-pulse-600 px-6 py-8 text-white">
          <h1 className="text-2xl font-bold">Welcome to HotelPulse</h1>
          <p className="mt-2 text-brand-100 max-w-2xl">
            Predictive intelligence platform that forecasts booking surges before they happen.
            Monitor demand signals, get actionable alerts, and prepare your property for peak periods.
          </p>
        </div>
        <div className="grid grid-cols-1 gap-4 p-6 sm:grid-cols-2 lg:grid-cols-4">
          <QuickStat
            icon={Building2}
            label="Properties"
            value="0"
            subtext="Add your first property"
          />
          <QuickStat
            icon={TrendingUp}
            label="Active Forecasts"
            value="0"
            subtext="No forecasts yet"
          />
          <QuickStat
            icon={Radio}
            label="Signal Sources"
            value="5"
            subtext="Ready to poll"
          />
          <QuickStat
            icon={AlertTriangle}
            label="Active Alerts"
            value="0"
            subtext="All clear"
          />
        </div>
      </div>

      {/* Main Dashboard Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Left Column — Alerts & Timeline */}
        <div className="lg:col-span-2 space-y-6">
          <div className="card p-6">
            <div className="flex items-center justify-between mb-4">
              <h3 className="text-lg font-semibold text-gray-900">Forecast Timeline</h3>
              <select
                value={selectedCity}
                onChange={(e) => setSelectedCity(e.target.value)}
                className="rounded-lg border border-gray-200 px-3 py-1.5 text-sm text-gray-700 bg-white"
              >
                <option value="Bengaluru">Bengaluru</option>
                <option value="Mumbai">Mumbai</option>
                <option value="Delhi">Delhi</option>
                <option value="Jaipur">Jaipur</option>
                <option value="Goa">Goa</option>
              </select>
            </div>
            <ForecastTimeline data={[]} />
          </div>

          <div className="card p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Demand Surge Alerts</h3>
            <div className="space-y-3">
              <p className="text-sm text-gray-500 py-8 text-center">
                No surge alerts yet. Add a property and poll signal sources to see forecasts.
              </p>
            </div>
          </div>
        </div>

        {/* Right Column — Signals & Actions */}
        <div className="space-y-6">
          <div className="card p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Signal Sources</h3>
            <SignalFeed signals={[]} />
          </div>

          <div className="card p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-4">Quick Actions</h3>
            <ActionPanel actions={[]} />
          </div>
        </div>
      </div>

      {/* Getting Started Guide */}
      <div className="card p-6">
        <h3 className="text-lg font-semibold text-gray-900 mb-4">Getting Started</h3>
        <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
          <StepCard
            step={1}
            title="Add a Property"
            description="Register your hotel property with room count, location, and pricing details."
            action="Add Property"
            href="/properties"
          />
          <StepCard
            step={2}
            title="Poll Signal Sources"
            description="Fetch demand signals from sports, festivals, news, weather, and social media."
            action="Poll Signals"
            href="/signals"
          />
          <StepCard
            step={3}
            title="Generate Forecasts"
            description="Run the ML pipeline to generate occupancy predictions and surge alerts."
            action="View Forecasts"
            href="/forecasts"
          />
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
}: {
  icon: any;
  label: string;
  value: string;
  subtext: string;
}) {
  return (
    <div className="flex items-center gap-4 rounded-lg border border-gray-100 p-4">
      <div className="rounded-lg bg-brand-50 p-3">
        <Icon className="h-6 w-6 text-brand-600" />
      </div>
      <div>
        <p className="text-sm text-gray-500">{label}</p>
        <p className="text-2xl font-bold text-gray-900">{value}</p>
        <p className="text-xs text-gray-400">{subtext}</p>
      </div>
    </div>
  );
}

function StepCard({
  step,
  title,
  description,
  action,
  href,
}: {
  step: number;
  title: string;
  description: string;
  action: string;
  href: string;
}) {
  return (
    <a
      href={href}
      className="group rounded-lg border border-gray-200 p-5 hover:border-brand-300 hover:shadow-sm transition-all"
    >
      <div className="flex h-8 w-8 items-center justify-center rounded-full bg-brand-100 text-sm font-bold text-brand-700 mb-3">
        {step}
      </div>
      <h4 className="font-semibold text-gray-900 group-hover:text-brand-700 transition-colors">
        {title}
      </h4>
      <p className="mt-1 text-sm text-gray-500">{description}</p>
      <span className="mt-3 inline-block text-sm font-medium text-brand-600 group-hover:text-brand-700">
        {action} →
      </span>
    </a>
  );
}
