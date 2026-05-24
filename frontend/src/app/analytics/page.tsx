"use client";

import { useState } from "react";
import {
  BarChart3,
  TrendingUp,
  Target,
  Activity,
  MapPin,
  Calendar,
  Download,
} from "lucide-react";

export default function AnalyticsPage() {
  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-gray-900">Analytics</h1>
          <p className="text-sm text-gray-500 mt-1">
            Insights and performance metrics across your portfolio
          </p>
        </div>
        <div className="flex items-center gap-3">
          <select className="rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-700 bg-white">
            <option>Last 30 days</option>
            <option>Last 90 days</option>
            <option>Last 6 months</option>
            <option>Last year</option>
          </select>
          <button className="flex items-center gap-2 rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50 transition-colors">
            <Download className="h-4 w-4" />
            Export
          </button>
        </div>
      </div>

      {/* Performance Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <div className="card p-4">
          <div className="flex items-center justify-between">
            <p className="stat-label">Forecast Accuracy (MAPE)</p>
            <Target className="h-4 w-4 text-brand-500" />
          </div>
          <p className="stat-value text-gray-900 mt-1">--%</p>
          <p className="text-xs text-gray-400 mt-1">Target: &lt;15%</p>
        </div>
        <div className="card p-4">
          <div className="flex items-center justify-between">
            <p className="stat-label">Avg Lead Time</p>
            <Calendar className="h-4 w-4 text-green-500" />
          </div>
          <p className="stat-value text-gray-900 mt-1">-- days</p>
          <p className="text-xs text-gray-400 mt-1">Target: &gt;14 days</p>
        </div>
        <div className="card p-4">
          <div className="flex items-center justify-between">
            <p className="stat-label">Action Rate</p>
            <Activity className="h-4 w-4 text-pulse-500" />
          </div>
          <p className="stat-value text-gray-900 mt-1">--%</p>
          <p className="text-xs text-gray-400 mt-1">Target: &gt;60%</p>
        </div>
        <div className="card p-4">
          <div className="flex items-center justify-between">
            <p className="stat-label">False Positive Rate</p>
            <BarChart3 className="h-4 w-4 text-red-500" />
          </div>
          <p className="stat-value text-gray-900 mt-1">--%</p>
          <p className="text-xs text-gray-400 mt-1">Target: &lt;20%</p>
        </div>
      </div>

      {/* Main Grid */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Demand Trends */}
        <div className="card p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            Demand Trends
          </h3>
          <div className="py-12 text-center">
            <TrendingUp className="mx-auto h-12 w-12 text-gray-300" />
            <p className="mt-3 text-sm text-gray-500">
              Connect booking data to see demand trends
            </p>
          </div>
        </div>

        {/* City Hotspots */}
        <div className="card p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            Demand Hotspots
          </h3>
          <div className="py-12 text-center">
            <MapPin className="mx-auto h-12 w-12 text-gray-300" />
            <p className="mt-3 text-sm text-gray-500">
              Poll signal sources to identify hotspots
            </p>
          </div>
        </div>

        {/* Signal Timeline */}
        <div className="card p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            Signal Activity Timeline
          </h3>
          <div className="py-12 text-center">
            <Activity className="mx-auto h-12 w-12 text-gray-300" />
            <p className="mt-3 text-sm text-gray-500">
              No signal data yet. Poll your sources.
            </p>
          </div>
        </div>

        {/* Model Performance */}
        <div className="card p-6">
          <h3 className="text-lg font-semibold text-gray-900 mb-4">
            Prediction Model Performance
          </h3>
          <div className="space-y-4">
            <div>
              <div className="flex justify-between text-sm mb-1">
                <span className="text-gray-600">Accuracy</span>
                <span className="text-gray-400">--%</span>
              </div>
              <div className="h-2 rounded-full bg-gray-100">
                <div className="h-2 rounded-full bg-brand-500" style={{ width: "0%" }} />
              </div>
            </div>
            <div>
              <div className="flex justify-between text-sm mb-1">
                <span className="text-gray-600">Precision</span>
                <span className="text-gray-400">--%</span>
              </div>
              <div className="h-2 rounded-full bg-gray-100">
                <div className="h-2 rounded-full bg-green-500" style={{ width: "0%" }} />
              </div>
            </div>
            <div>
              <div className="flex justify-between text-sm mb-1">
                <span className="text-gray-600">Recall</span>
                <span className="text-gray-400">--%</span>
              </div>
              <div className="h-2 rounded-full bg-gray-100">
                <div className="h-2 rounded-full bg-pulse-500" style={{ width: "0%" }} />
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
