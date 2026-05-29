"use client";

import { TimeseriesPoint } from "@/types";
import {
  Area,
  AreaChart,
  CartesianGrid,
  Line,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

interface ForecastTimelineProps {
  data: TimeseriesPoint[];
  baseline?: number;
}

function CustomTooltip({ active, payload, label }: any) {
  if (!active || !payload?.length) return null;
  const occ = payload.find((p: any) => p.dataKey === "occupancy");
  const upper = payload.find((p: any) => p.dataKey === "upper");
  const lower = payload.find((p: any) => p.dataKey === "lower");

  return (
    <div className="rounded-xl border border-gray-200 bg-white px-4 py-3 shadow-card-md text-xs">
      <p className="font-semibold text-gray-700 mb-2">{label}</p>
      {occ && (
        <div className="flex items-center gap-2 mb-1">
          <span className="h-2 w-2 rounded-full bg-brand-500 flex-shrink-0" />
          <span className="text-gray-600">Forecast:</span>
          <span className="font-bold text-gray-900">{Math.round(occ.value)}%</span>
        </div>
      )}
      {upper && lower && (
        <div className="flex items-center gap-2 text-gray-400">
          <span className="h-2 w-2 rounded-full bg-brand-200 flex-shrink-0" />
          <span>Range:</span>
          <span>{Math.round(lower.value)}% – {Math.round(upper.value)}%</span>
        </div>
      )}
    </div>
  );
}

export function ForecastTimeline({ data, baseline = 65 }: ForecastTimelineProps) {
  if (!data || data.length === 0) {
    return (
      <div className="flex items-center justify-center h-64">
        <div className="text-center space-y-3">
          <div className="mx-auto w-16 h-16 rounded-2xl bg-gray-100 flex items-center justify-center">
            <svg className="w-8 h-8 text-gray-300" fill="none" viewBox="0 0 24 24" stroke="currentColor">
              <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5} d="M7 12l3-3 3 3 4-4M8 21l4-4 4 4M3 4h18M4 4h16v12a1 1 0 01-1 1H5a1 1 0 01-1-1V4z" />
            </svg>
          </div>
          <div>
            <p className="text-sm font-medium text-gray-600">No forecast data</p>
            <p className="text-xs text-gray-400 mt-0.5">Generate a forecast to see the timeline</p>
          </div>
        </div>
      </div>
    );
  }

  const chartData = data.map((point) => ({
    date: new Date(point.date).toLocaleDateString("en-IN", { day: "numeric", month: "short" }),
    occupancy: parseFloat((point.predicted_occupancy ?? 0).toFixed(1)),
    lower: parseFloat((point.lower_bound ?? 0).toFixed(1)),
    upper: parseFloat((point.upper_bound ?? 0).toFixed(1)),
  }));

  const maxOcc = Math.max(...chartData.map((d) => d.occupancy));
  const surgeThreshold = baseline + 15;

  return (
    <div className="h-72">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={chartData} margin={{ top: 4, right: 4, left: -10, bottom: 0 }}>
          <defs>
            <linearGradient id="occupancyGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#3b82f6" stopOpacity={0.25} />
              <stop offset="90%" stopColor="#3b82f6" stopOpacity={0.02} />
            </linearGradient>
            <linearGradient id="ciGrad" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#bfdbfe" stopOpacity={0.4} />
              <stop offset="100%" stopColor="#bfdbfe" stopOpacity={0.05} />
            </linearGradient>
          </defs>

          <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />

          <XAxis
            dataKey="date"
            tick={{ fontSize: 10, fill: "#94a3b8" }}
            tickLine={false}
            axisLine={false}
            interval="preserveStartEnd"
            tickMargin={8}
          />
          <YAxis
            domain={[Math.max(0, baseline - 20), Math.min(100, maxOcc + 8)]}
            tick={{ fontSize: 10, fill: "#94a3b8" }}
            tickLine={false}
            axisLine={false}
            tickFormatter={(v) => `${v}%`}
          />

          <Tooltip content={<CustomTooltip />} cursor={{ stroke: "#e2e8f0", strokeWidth: 1 }} />

          {/* Baseline reference */}
          <ReferenceLine
            y={baseline}
            stroke="#f97316"
            strokeDasharray="5 3"
            strokeWidth={1.5}
            label={{ value: `Baseline ${baseline}%`, position: "insideTopRight", fontSize: 9, fill: "#f97316", dx: -4, dy: 4 }}
          />

          {/* Surge threshold */}
          {surgeThreshold <= 100 && (
            <ReferenceLine
              y={surgeThreshold}
              stroke="#ef4444"
              strokeDasharray="3 3"
              strokeWidth={1}
              label={{ value: "Surge", position: "insideTopRight", fontSize: 9, fill: "#ef4444", dx: -4, dy: 4 }}
            />
          )}

          {/* CI band upper */}
          <Area
            type="monotone"
            dataKey="upper"
            stroke="none"
            fill="url(#ciGrad)"
            fillOpacity={1}
            legendType="none"
            activeDot={false}
            dot={false}
          />
          {/* CI band lower (white fill removes lower part) */}
          <Area
            type="monotone"
            dataKey="lower"
            stroke="none"
            fill="white"
            fillOpacity={1}
            legendType="none"
            activeDot={false}
            dot={false}
          />

          {/* Main forecast line */}
          <Area
            type="monotone"
            dataKey="occupancy"
            stroke="#3b82f6"
            strokeWidth={2.5}
            fill="url(#occupancyGrad)"
            dot={false}
            activeDot={{ r: 5, fill: "#3b82f6", stroke: "#fff", strokeWidth: 2 }}
          />

          {/* Baseline flat line */}
          <Line
            type="monotone"
            dataKey={() => baseline}
            stroke="#f97316"
            strokeDasharray="5 3"
            strokeWidth={0}
            dot={false}
            legendType="none"
            activeDot={false}
          />
        </AreaChart>
      </ResponsiveContainer>

      {/* Legend */}
      <div className="flex items-center gap-5 mt-3 px-1">
        <div className="flex items-center gap-1.5">
          <span className="block h-0.5 w-5 bg-brand-500 rounded" />
          <span className="text-[11px] text-gray-500">Predicted</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="block h-2 w-5 rounded bg-brand-200 opacity-60" />
          <span className="text-[11px] text-gray-500">Confidence band</span>
        </div>
        <div className="flex items-center gap-1.5">
          <span className="block h-0.5 w-5 bg-pulse-500" style={{ borderTop: "2px dashed #f97316" }} />
          <span className="text-[11px] text-gray-500">Baseline</span>
        </div>
      </div>
    </div>
  );
}
