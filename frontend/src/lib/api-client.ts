/**
 * HotelPulse API client — connects the Next.js frontend to the FastAPI backend.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

async function request<T>(
  endpoint: string,
  options: RequestInit = {}
): Promise<T> {
  const url = `${API_BASE}${endpoint}`;
  const headers: HeadersInit = {
    "Content-Type": "application/json",
    ...options.headers,
  };

  const response = await fetch(url, { ...options, headers });

  if (!response.ok) {
    const error = await response.text().catch(() => "Unknown error");
    throw new ApiError(response.status, error);
  }

  return response.json();
}

export const api = {
  // Health
  health: () => request<{ status: string }>("/health"),

  // Properties
  properties: {
    list: (params?: { city?: string; is_active?: boolean }) => {
      const searchParams = new URLSearchParams();
      if (params?.city) searchParams.set("city", params.city);
      if (params?.is_active !== undefined)
        searchParams.set("is_active", String(params.is_active));
      const qs = searchParams.toString();
      return request<any[]>(`/properties${qs ? `?${qs}` : ""}`);
    },
    get: (id: string) => request<any>(`/properties/${id}`),
    create: (data: any) =>
      request<any>("/properties", {
        method: "POST",
        body: JSON.stringify(data),
      }),
    dashboard: (id: string) => request<any>(`/properties/${id}/dashboard`),
    generateForecast: (id: string) =>
      request<any>(`/properties/${id}/generate-forecast`, { method: "POST" }),
  },

  // Forecasts
  forecasts: {
    list: (params?: { property_id?: string; is_active?: boolean }) => {
      const searchParams = new URLSearchParams();
      if (params?.property_id)
        searchParams.set("property_id", params.property_id);
      if (params?.is_active !== undefined)
        searchParams.set("is_active", String(params.is_active));
      const qs = searchParams.toString();
      return request<any>(`/forecasts${qs ? `?${qs}` : ""}`);
    },
    get: (id: string) => request<any>(`/forecasts/${id}`),
    acknowledge: (id: string) =>
      request<any>(`/forecasts/${id}/acknowledge`, { method: "POST" }),
    generate: (id: string) =>
      request<any>(`/forecasts/${id}/generate`, { method: "POST" }),
  },

  // Signals
  signals: {
    list: (params?: { city?: string; category?: string }) => {
      const searchParams = new URLSearchParams();
      if (params?.city) searchParams.set("city", params.city);
      if (params?.category) searchParams.set("category", params.category);
      const qs = searchParams.toString();
      return request<any[]>(`/signals${qs ? `?${qs}` : ""}`);
    },
    summary: (city?: string) =>
      request<any>(`/signals/summary${city ? `?city=${city}` : ""}`),
    poll: (sourceType: string) =>
      request<any>(`/signals/poll/${sourceType}`, { method: "POST" }),
    actionPlan: (id: string) =>
      request<{ signal_id: string; plan: string }>(`/signals/${id}/action-plan`, { method: "POST" }),
  },

  // Bookings
  bookings: {
    insights: (params?: { days_ahead?: number }) => {
      const searchParams = new URLSearchParams();
      if (params?.days_ahead)
        searchParams.set("days_ahead", String(params.days_ahead));
      const qs = searchParams.toString();
      return request<any>(`/bookings/insights${qs ? `?${qs}` : ""}`);
    },
  },

  // Alerts
  alerts: {
    list: (params?: { severity?: string; city?: string; category?: string; page?: number; page_size?: number }) => {
      const searchParams = new URLSearchParams();
      if (params?.severity) searchParams.set("severity", params.severity);
      if (params?.city) searchParams.set("city", params.city);
      if (params?.category) searchParams.set("category", params.category);
      if (params?.page) searchParams.set("page", String(params.page));
      if (params?.page_size) searchParams.set("page_size", String(params.page_size));
      const qs = searchParams.toString();
      return request<any>(`/alerts${qs ? `?${qs}` : ""}`);
    },
    stats: () => request<any>("/alerts/stats"),
    generate: () => request<any>("/alerts/generate", { method: "POST" }),
    acknowledge: (alertId: string) =>
      request<any>(`/alerts/${alertId}/acknowledge`, { method: "POST" }),
  },

  // Intelligence
  intelligence: {
    heatmap: (params?: { days_ahead?: number; min_signals?: number }) => {
      const searchParams = new URLSearchParams();
      if (params?.days_ahead)
        searchParams.set("days_ahead", String(params.days_ahead));
      if (params?.min_signals !== undefined)
        searchParams.set("min_signals", String(params.min_signals));
      const qs = searchParams.toString();
      return request<any>(`/intelligence/heatmap${qs ? `?${qs}` : ""}`);
    },
    cityDetail: (city: string, params?: { days_ahead?: number }) => {
      const searchParams = new URLSearchParams();
      if (params?.days_ahead)
        searchParams.set("days_ahead", String(params.days_ahead));
      const qs = searchParams.toString();
      return request<any>(`/intelligence/city/${encodeURIComponent(city)}${qs ? `?${qs}` : ""}`);
    },
    trends: (params?: { city?: string; days_back?: number }) => {
      const searchParams = new URLSearchParams();
      if (params?.city) searchParams.set("city", params.city);
      if (params?.days_back)
        searchParams.set("days_back", String(params.days_back));
      const qs = searchParams.toString();
      return request<any>(`/intelligence/trends${qs ? `?${qs}` : ""}`);
    },
  },

  // Analytics
  analytics: {
    overview: () => request<any>("/analytics/overview"),
    hotspots: (params?: { days_ahead?: number; min_impact?: number }) => {
      const searchParams = new URLSearchParams();
      if (params?.days_ahead)
        searchParams.set("days_ahead", String(params.days_ahead));
      if (params?.min_impact)
        searchParams.set("min_impact", String(params.min_impact));
      const qs = searchParams.toString();
      return request<any>(`/analytics/hotspots${qs ? `?${qs}` : ""}`);
    },
    trends: (params?: { city?: string; days_back?: number }) => {
      const searchParams = new URLSearchParams();
      if (params?.city) searchParams.set("city", params.city);
      if (params?.days_back)
        searchParams.set("days_back", String(params.days_back));
      const qs = searchParams.toString();
      return request<any>(`/analytics/trends${qs ? `?${qs}` : ""}`);
    },
    performance: () => request<any>("/analytics/performance"),
    signalTimeline: (params?: { city?: string; days_ahead?: number }) => {
      const searchParams = new URLSearchParams();
      if (params?.city) searchParams.set("city", params.city);
      if (params?.days_ahead)
        searchParams.set("days_ahead", String(params.days_ahead));
      const qs = searchParams.toString();
      return request<any>(`/analytics/signals/timeline${qs ? `?${qs}` : ""}`);
    },
  },
};
