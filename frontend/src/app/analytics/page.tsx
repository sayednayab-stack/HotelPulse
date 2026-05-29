"use client";

import { useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  ResponsiveContainer,
  LineChart,
  Line,
  Legend,
} from "recharts";
import {
  BarChart3,
  TrendingUp,
  Target,
  Activity,
  MapPin,
  Calendar,
  Download,
  ArrowUpRight,
} from "lucide-react";

const demandTrends = [
  { month: "Nov", occupancy: 68, forecast: 70, signals: 4 },
  { month: "Dec", occupancy: 82, forecast: 79, signals: 8 },
  { month: "Jan", occupancy: 75, forecast: 74, signals: 6 },
  { month: "Feb", occupancy: 71, forecast: 73, signals: 5 },
  { month: "Mar", occupancy: 88, forecast: 85, signals: 11 },
  { month: "Apr", occupancy: 79, forecast: 81, signals: 9 },
];

const hotspots = [
  { city: "Bengaluru", signals: 12, avgImpact: 42, trend: "+18%" },
  { city: "Mumbai",    signals: 9,  avgImpact: 35, trend: "+12%" },
  { city: "Delhi",     signals: 7,  avgImpact: 28, trend: "+8%"  },
  { city: "Jaipur",    signals: 5,  avgImpact: 31, trend: "+15%" },
  { city: "Goa",       signals: 4,  avgImpact: 22, trend: "+5%"  },
];

const signalTimeline = [
  { week: "W1 Mar", sports: 3, festivals: 2, news: 1, weather: 1 },
  { week: "W2 Mar", sports: 5, festivals: 1, news: 2, weather: 2 },
  { week: "W3 Mar", sports: 2, festivals: 4, news: 3, weather: 1 },
  { week: "W4 Mar", sports: 4, festivals: 2, news: 2, weather: 3 },
  { week: "W1 Apr", sports: 6, festivals: 3, news: 1, weather: 2 },
];

const METRICS = [
  { label: "Forecast Accuracy (MAPE)", value: "11.4%",  target: "<15%",  color: "text-green-600",  bar: "bg-green-500",  pct: 76, icon: Target,   iconColor: "text-green-500",   iconBg: "bg-green-50" },
  { label: "Avg Lead Time",            value: "14 days", target: ">14d",  color: "text-brand-600",  bar: "bg-brand-500",  pct: 70, icon: Calendar, iconColor: "text-brand-500",   iconBg: "bg-brand-50" },
  { label: "Action Rate",              value: "68%",     target: ">60%",  color: "text-purple-600", bar: "bg-purple-500", pct: 68, icon: Activity, iconColor: "text-purple-500",  iconBg: "bg-purple-50" },
  { label: "False Positive Rate",      value: "14%",     target: "<20%",  color: "text-pulse-600",  bar: "bg-pulse-500",  pct: 30, icon: BarChart3, iconColor: "text-pulse-500", iconBg: "bg-pulse-50" },
];

export default function AnalyticsPage() {
  const [period, setPeriod] = useState("Last 30 days");

  return (
    <div className="space-y-6 animate-fade-in">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Analytics</h1>
          <p className="text-sm text-gray-400 mt-0.5">
            Insights and performance metrics across your portfolio
          </p>
        </div>
        <div className="flex items-center gap-3">
          <select
            id="analytics-period"
            name="analytics-period"
            value={period}
            onChange={(e) => setPeriod(e.target.value)}
            className="select text-sm"
          >
            <option>Last 30 days</option>
            <option>Last 90 days</option>
            <option>Last 6 months</option>
            <option>Last year</option>
          </select>
          <button className="btn-secondary">
            <Download className="h-4 w-4" />
            Export
          </button>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {METRICS.map((m) => {
          const Icon = m.icon;
          return (
            <div key={m.label} className="card p-5 hover:shadow-card-md transition-shadow">
              <div className="flex items-center justify-between mb-3">
                <div className={`rounded-lg p-2 ${m.iconBg}`}>
                  <Icon className={`h-4 w-4 ${m.iconColor}`} />
                </div>
                <span className="text-[10px] font-medium text-gray-400 border border-gray-200 rounded-full px-2 py-0.5">
                  Target {m.target}
                </span>
              </div>
              <p className={`text-2xl font-bold ${m.color}`}>{m.value}</p>
              <p className="text-xs text-gray-500 mt-0.5">{m.label}</p>
              <div className="mt-3 h-1.5 w-full rounded-full bg-gray-100 overflow-hidden">
                <div className={`h-full rounded-full ${m.bar}`} style={{ width: `${m.pct}%` }} />
              </div>
            </div>
          );
        })}
      </div>

      {/* Main Charts Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Occupancy vs Forecast */}
        <div className="card p-6">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h3 className="text-base font-semibold text-gray-900">Occupancy vs Forecast</h3>
              <p className="text-xs text-gray-400 mt-0.5">Actual vs predicted occupancy (%)</p>
            </div>
            <span className="badge badge-info">Demo data</span>
          </div>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={demandTrends} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="month" tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
                <YAxis domain={[60, 95]} tick={{ fontSize: 11, fill: "#94a3b8" }} tickLine={false} axisLine={false} tickFormatter={(v) => `${v}%`} />
                <Tooltip
                  contentStyle={{ borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 12 }}
                  formatter={(v: number, name: string) => [`${v}%`, name === "occupancy" ? "Actual" : "Forecast"]}
                />
                <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 11 }} />
                <Line type="monotone" dataKey="occupancy" stroke="#3b82f6" strokeWidth={2.5} dot={{ r: 3, fill: "#3b82f6" }} name="Actual" />
                <Line type="monotone" dataKey="forecast" stroke="#f97316" strokeWidth={2} strokeDasharray="5 3" dot={false} name="Forecast" />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Demand Hotspots */}
        <div className="card p-6">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h3 className="text-base font-semibold text-gray-900">Demand Hotspots</h3>
              <p className="text-xs text-gray-400 mt-0.5">Top cities by signal intensity</p>
            </div>
            <MapPin className="h-4 w-4 text-gray-300" />
          </div>
          <div className="space-y-3">
            {hotspots.map((h, i) => (
              <div key={h.city} className="flex items-center gap-3">
                <span className="text-xs font-bold text-gray-300 w-4 flex-shrink-0">{i + 1}</span>
                <div className="flex-1">
                  <div className="flex items-center justify-between mb-1">
                    <span className="text-sm font-medium text-gray-800">{h.city}</span>
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-gray-500">{h.signals} signals</span>
                      <span className="flex items-center gap-0.5 text-xs font-semibold text-green-600">
                        <ArrowUpRight className="h-3 w-3" />{h.trend}
                      </span>
                    </div>
                  </div>
                  <div className="h-1.5 rounded-full bg-gray-100 overflow-hidden">
                    <div
                      className="h-full rounded-full bg-gradient-to-r from-brand-500 to-pulse-500"
                      style={{ width: `${(h.avgImpact / 50) * 100}%` }}
                    />
                  </div>
                </div>
                <span className="text-xs font-semibold text-gray-600 w-12 text-right">+{h.avgImpact}%</span>
              </div>
            ))}
          </div>
        </div>

        {/* Signal Activity Timeline */}
        <div className="card p-6">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h3 className="text-base font-semibold text-gray-900">Signal Activity Timeline</h3>
              <p className="text-xs text-gray-400 mt-0.5">Signals ingested per week by category</p>
            </div>
            <Activity className="h-4 w-4 text-gray-300" />
          </div>
          <div className="h-52">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={signalTimeline} margin={{ top: 4, right: 4, left: -16, bottom: 0 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="week" tick={{ fontSize: 10, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
                <YAxis tick={{ fontSize: 10, fill: "#94a3b8" }} tickLine={false} axisLine={false} />
                <Tooltip contentStyle={{ borderRadius: 10, border: "1px solid #e2e8f0", fontSize: 11 }} />
                <Legend iconType="circle" iconSize={8} wrapperStyle={{ fontSize: 10 }} />
                <Bar dataKey="sports"    stackId="a" fill="#3b82f6" radius={[0,0,0,0]} name="Sports" />
                <Bar dataKey="festivals" stackId="a" fill="#a855f7" radius={[0,0,0,0]} name="Festivals" />
                <Bar dataKey="news"      stackId="a" fill="#06b6d4" radius={[0,0,0,0]} name="News" />
                <Bar dataKey="weather"   stackId="a" fill="#f97316" radius={[4,4,0,0]} name="Weather" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Model Performance */}
        <div className="card p-6">
          <div className="flex items-center justify-between mb-5">
            <div>
              <h3 className="text-base font-semibold text-gray-900">ML Model Performance</h3>
              <p className="text-xs text-gray-400 mt-0.5">Prediction quality metrics</p>
            </div>
            <TrendingUp className="h-4 w-4 text-gray-300" />
          </div>
          <div className="space-y-5">
            {[
              { label: "Accuracy",  value: "88.6%", pct: 88, color: "from-brand-500 to-brand-600" },
              { label: "Precision", value: "82.1%", pct: 82, color: "from-green-500 to-green-600" },
              { label: "Recall",    value: "79.4%", pct: 79, color: "from-pulse-500 to-pulse-600" },
              { label: "F1 Score",  value: "80.7%", pct: 80, color: "from-purple-500 to-purple-600" },
            ].map((m) => (
              <div key={m.label}>
                <div className="flex items-center justify-between mb-1.5">
                  <span className="text-sm font-medium text-gray-700">{m.label}</span>
                  <span className="text-sm font-bold text-gray-900">{m.value}</span>
                </div>
                <div className="h-2 w-full rounded-full bg-gray-100 overflow-hidden">
                  <div
                    className={`h-full rounded-full bg-gradient-to-r ${m.color} transition-all duration-700`}
                    style={{ width: `${m.pct}%` }}
                  />
                </div>
              </div>
            ))}
            <p className="text-[11px] text-gray-400 pt-1">
              Based on 6-month backtesting on Indian hotel demand data. Demo metrics — connect live data for actuals.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
}
