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
  source_logo_url?: string;
  source_url?: string;
  source_name_display?: string;
  image_url?: string;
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

// ── Intelligence Types ─────────────────────────────────────────────

export interface CityIntelligence {
  city: string;
  demand_score: number;
  severity: "critical" | "high" | "medium" | "low";
  components: {
    density: number;
    impact: number;
    confidence: number;
    proximity_bonus: number;
    diversity_bonus: number;
  };
  signal_count: number;
  avg_impact_pct: number;
  total_impact_pct: number;
  top_categories: [string, number][];
  nearest_event: string | null;
  days_to_nearest_event: number | null;
  anomaly: {
    has_anomaly: boolean;
    severity: string;
    summary: string;
    details: any[];
  };
  trend: "rising" | "stable" | "declining";
  revenue_impact: {
    additional_room_nights: number;
    room_revenue_inr: number;
    ancillary_revenue_inr: number;
    total_revenue_impact_inr: number;
    revpar_lift_pct: number;
    baseline_revpar_inr: number;
    peak_revpar_inr: number;
    avg_room_rate_used: number;
    total_rooms_used: number;
  };
  forecast_count: number;
}

export interface TrendPoint {
  date: string;
  demand_score: number;
  signal_count: number;
  severity: string;
}

export interface IntelligenceTrends {
  city: string | null;
  period_days: number;
  trend_points: TrendPoint[];
  trend_direction: string;
  avg_score: number;
  peak_score: number;
  signal_velocity: number;
  insights: string[];
  generated_at: string;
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

export interface AlertItem {
  id: string;
  signal_id: string | null;
  forecast_id: string | null;
  title: string;
  description: string | null;
  severity: "critical" | "high" | "medium" | "low";
  category: "surge" | "weather_advisory" | "event_signal" | "system";
  confidence_pct: number;
  city: string | null;
  state: string | null;
  expected_impact_pct: number | null;
  is_acknowledged: boolean;
  acknowledged_at: string | null;
  generated_at: string;
  expires_at: string | null;
  extra_data: Record<string, unknown> | null;
}

export interface BookingPrediction {
  date: string;
  predicted_bookings: number;
  predicted_revenue: number;
  confidence_pct: number;
  avg_rate: number;
  channel_breakdown: {
    direct: number;
    ota: number;
    corporate: number;
    other: number;
  };
  traveler_type_breakdown: {
    leisure: number;
    business: number;
    group: number;
  };
  occupancy_pct: number;
  revpar: number;
}

export interface BookingInsight {
  period_start: string;
  period_end: string;
  total_predicted_bookings: number;
  total_predicted_revenue: number;
  avg_occupancy_pct: number;
  avg_revpar: number;
  peak_date: string;
  peak_occupancy_pct: number;
  top_channel: string;
  top_traveler_type: string;
  signal_driven_lift_pct: number;
  predictions: BookingPrediction[];
  events_in_period: string[];
  recommended_rate_adjustment: string;
}

export interface AlertStats {
  total_active: number;
  by_severity: Record<string, number>;
  by_category: Record<string, number>;
  by_city: Record<string, number>;
  acknowledged_today: number;
  critical_count: number;
}
