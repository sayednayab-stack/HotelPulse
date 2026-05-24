export interface Property {
  id: string;
  name: string;
  brand?: string;
  chain_group?: string;
  city: string;
  state: string;
  country: string;
  tier?: string;
  total_rooms: number;
  avg_room_rate?: number;
  star_rating?: number;
  is_active: boolean;
  created_at: string;
  updated_at: string;
}

export interface Signal {
  id: string;
  source_id: string;
  category: SignalCategory;
  title: string;
  description?: string;
  url?: string;
  city?: string;
  state?: string;
  country: string;
  event_start_date?: string;
  event_end_date?: string;
  detected_at: string;
  expected_impact_pct?: number;
  confidence?: number;
  signal_strength?: number;
  raw_data?: Record<string, unknown>;
  created_at: string;
}

export type SignalCategory =
  | "sports"
  | "festival"
  | "wedding"
  | "academic"
  | "corporate"
  | "tourism"
  | "infrastructure"
  | "geopolitical"
  | "social_media"
  | "health"
  | "weather"
  | "business"
  | "other";

export interface Forecast {
  id: string;
  property_id: string;
  spike_summary: string;
  confidence_level: "high" | "medium" | "low";
  confidence_pct: number;
  predicted_start: string;
  predicted_peak?: string;
  predicted_end: string;
  lead_time_days: number;
  expected_occupancy_lift_pct: number;
  expected_occupancy_peak_pct: number;
  baseline_occupancy_pct: number;
  revpar_impact_estimate?: number;
  is_active: boolean;
  is_actioned: boolean;
  explanation?: string;
  created_at: string;
  updated_at: string;
}

export interface ForecastAction {
  id: string;
  forecast_id: string;
  category: ActionCategory;
  action_text: string;
  priority: number;
  is_completed: boolean;
  created_at: string;
}

export type ActionCategory =
  | "pricing"
  | "staffing"
  | "inventory"
  | "supplies"
  | "guest_service";

export interface ForecastDetail {
  forecast: Forecast;
  actions: ForecastAction[];
  signals: Signal[];
}

export interface DashboardData {
  property: Property;
  forecast: PredictionResult;
  alerts: SurgeAlert[];
  signal_summary: {
    city: string;
    total_signals: number;
    by_category: Record<string, number>;
  };
}

export interface PredictionResult {
  property_id: string;
  city: string;
  forecast_horizon_days: number;
  baseline_occupancy_pct: number;
  avg_predicted_occupancy: number;
  peak_predicted_occupancy: number;
  forecast_timeseries: TimeseriesPoint[];
  surge_alerts: SurgeAlert[];
  surge_count: number;
  generated_at: string;
}

export interface TimeseriesPoint {
  date: string;
  predicted_occupancy: number;
  lower_bound: number;
  upper_bound: number;
}

export interface SurgeAlert {
  spike_summary: string;
  confidence_level: "high" | "medium" | "low";
  confidence_pct: number;
  confidence_reason: string;
  timing_window: {
    start: string;
    peak: string;
    end: string;
    lead_time_days: number;
  };
  expected_occupancy_lift_pct: number;
  expected_occupancy_peak_pct: number;
  baseline_occupancy_pct: number;
  cause_breakdown: CauseBreakdown[];
  recommended_actions: RecommendedAction[];
  explanation: string;
}

export interface CauseBreakdown {
  signal_name: string;
  weight: string;
  details: string;
}

export interface RecommendedAction {
  category: ActionCategory;
  action_text: string;
  priority: number;
}
