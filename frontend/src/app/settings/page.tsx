"use client";

import { useState, useEffect } from "react";
import {
  Key,
  Bell,
  TrendingUp,
  Building2,
  Globe,
  Save,
  CheckCircle2,
  Loader2,
  Eye,
  EyeOff,
  Link2,
  Unlink,
} from "lucide-react";
import { cn } from "@/lib/utils";

type SettingsSection = "api" | "notifications" | "forecast" | "property";
type ServiceStatus = "connected" | "disconnected" | "connecting";

interface ApiService {
  id: string;
  name: string;
  status: ServiceStatus;
  description: string;
  keyValue: string;
}

const sections: { id: SettingsSection; label: string; icon: React.ElementType }[] = [
  { id: "api", label: "API Configuration", icon: Key },
  { id: "notifications", label: "Notifications", icon: Bell },
  { id: "forecast", label: "Forecast Defaults", icon: TrendingUp },
  { id: "property", label: "Property Settings", icon: Building2 },
];

export default function SettingsPage() {
  const [activeSection, setActiveSection] = useState<SettingsSection>("api");
  const [saved, setSaved] = useState(false);
  const [showKeys, setShowKeys] = useState<Record<string, boolean>>({});
  const [saving, setSaving] = useState(false);
  const [currentTime, setCurrentTime] = useState("");

  // API services with mutable state
  const [apiServices, setApiServices] = useState<ApiService[]>([
    { id: "newsapi", name: "NewsAPI", status: "connected", description: "Fetch business news & event signals", keyValue: "••••••••••••••••" },
    { id: "openweather", name: "OpenWeatherMap", status: "disconnected", description: "Weather data for demand prediction", keyValue: "" },
    { id: "twitter", name: "X / Twitter API", status: "disconnected", description: "Trending travel & event hashtags", keyValue: "" },
    { id: "openai", name: "OpenAI LLM", status: "disconnected", description: "AI-powered forecast explanations", keyValue: "" },
  ]);

  // Avoid hydration mismatch for time display
  useEffect(() => {
    setCurrentTime(new Date().toLocaleString());
  }, []);

  // Notification preferences
  const [notifSettings, setNotifSettings] = useState({
    highConfidenceAlerts: true,
    mediumConfidenceAlerts: true,
    dailyDigest: false,
    emailAlerts: true,
  });

  // Forecast defaults
  const [forecastSettings, setForecastSettings] = useState({
    defaultHorizon: "30",
    confidenceThreshold: "medium",
    autoPoll: true,
    pollInterval: "60",
  });

  const handleSave = () => {
    setSaving(true);
    setTimeout(() => {
      setSaving(false);
      setSaved(true);
      setTimeout(() => setSaved(false), 2000);
    }, 800);
  };

  const toggleShowKey = (id: string) => {
    setShowKeys((prev) => ({ ...prev, [id]: !prev[id] }));
  };

  const handleConnect = (id: string) => {
    setApiServices((prev) =>
      prev.map((s) =>
        s.id === id ? { ...s, status: "connecting" as const } : s
      )
    );
    // Simulate connection
    setTimeout(() => {
      setApiServices((prev) =>
        prev.map((s) =>
          s.id === id ? { ...s, status: "connected" as const, keyValue: "••••••••••••••••" } : s
        )
      );
    }, 1200);
  };

  const handleDisconnect = (id: string) => {
    setApiServices((prev) =>
      prev.map((s) =>
        s.id === id ? { ...s, status: "disconnected" as const, keyValue: "" } : s
      )
    );
  };

  const handleKeyChange = (id: string, value: string) => {
    setApiServices((prev) =>
      prev.map((s) => (s.id === id ? { ...s, keyValue: value } : s))
    );
  };

  const StatusBadge = ({ status }: { status: ServiceStatus }) => (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-medium",
        status === "connected"
          ? "bg-green-50 text-green-700 ring-1 ring-green-600/20"
          : status === "connecting"
          ? "bg-blue-50 text-blue-600 ring-1 ring-blue-600/20"
          : "bg-gray-50 text-gray-500 ring-1 ring-gray-200"
      )}
    >
      <span
        className={cn(
          "h-1.5 w-1.5 rounded-full",
          status === "connected"
            ? "bg-green-500"
            : status === "connecting"
            ? "bg-blue-500 animate-pulse"
            : "bg-gray-300"
        )}
      />
      {status === "connected"
        ? "Connected"
        : status === "connecting"
        ? "Connecting..."
        : "Not configured"}
    </span>
  );

  return (
    <div className="flex gap-6 h-full">
      {/* Sidebar navigation */}
      <nav className="w-56 shrink-0 space-y-1">
        {sections.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            onClick={() => setActiveSection(id)}
            className={cn(
              "flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-colors text-left",
              activeSection === id
                ? "bg-brand-50 text-brand-700"
                : "text-gray-600 hover:bg-gray-100 hover:text-gray-900"
            )}
          >
            <Icon className="h-4 w-4" />
            {label}
          </button>
        ))}
      </nav>

      {/* Main content */}
      <div className="flex-1 space-y-6">
        <div className="flex items-center justify-between">
          <div>
            <h1 className="text-2xl font-bold text-gray-900">Settings</h1>
            <p className="text-sm text-gray-500 mt-1">
              Configure your HotelPulse instance
            </p>
          </div>
          <button
            onClick={handleSave}
            disabled={saving}
            className="flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50 transition-colors"
          >
            {saving ? (
              <Loader2 className="h-4 w-4 animate-spin" />
            ) : saved ? (
              <CheckCircle2 className="h-4 w-4 text-green-300" />
            ) : (
              <Save className="h-4 w-4" />
            )}
            {saving ? "Saving..." : saved ? "Saved!" : "Save Changes"}
          </button>
        </div>

        {/* API Configuration */}
        {activeSection === "api" && (
          <div className="space-y-4">
            <div className="card p-6">
              <h3 className="text-lg font-semibold text-gray-900 mb-1">
                Connected Services
              </h3>
              <p className="text-sm text-gray-500 mb-6">
                Manage external API integrations for signal ingestion and AI
                features
              </p>

              <div className="space-y-4">
                {apiServices.map((service) => {
                  const isConnecting = service.status === "connecting";
                  const isDisconnected = service.status === "disconnected";
                  const isConnected = service.status === "connected";

                  return (
                    <div
                    key={service.id}
                    className="rounded-lg border border-gray-200 p-4"
                  >
                    <div className="flex items-center justify-between mb-3">
                      <div className="flex items-center gap-3">
                        <div
                          className={cn(
                            "rounded-lg p-2",
                            service.status === "connected"
                              ? "bg-green-50"
                              : "bg-gray-50"
                          )}
                        >
                          <Globe
                            className={cn(
                              "h-4 w-4",
                              service.status === "connected"
                                ? "text-green-600"
                                : "text-gray-400"
                            )}
                          />
                        </div>
                        <div>
                          <p className="text-sm font-medium text-gray-900">
                            {service.name}
                          </p>
                          <p className="text-xs text-gray-500">
                            {service.description}
                          </p>
                        </div>
                      </div>                      <StatusBadge status={service.status} />
                    </div>

                    {isDisconnected && (
                      <div className="flex items-center gap-2">
                        <div className="relative flex-1">
                          <input
                            type={showKeys[service.id] ? "text" : "password"}
                            placeholder={`Enter ${service.name} API key...`}
                            value={service.keyValue}
                            onChange={(e) => handleKeyChange(service.id, e.target.value)}
                            disabled={isConnecting}
                            className="w-full rounded-lg border border-gray-200 px-3 py-2 pr-10 text-sm text-gray-700 placeholder:text-gray-400 focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500 disabled:bg-gray-50 disabled:text-gray-400"
                          />
                          <button
                            type="button"
                            onClick={() => toggleShowKey(service.id)}
                            className="absolute right-2 top-1/2 -translate-y-1/2 text-gray-400 hover:text-gray-600"
                          >
                            {showKeys[service.id] ? (
                              <EyeOff className="h-4 w-4" />
                            ) : (
                              <Eye className="h-4 w-4" />
                            )}
                          </button>
                        </div>
                        <button
                          onClick={() => handleConnect(service.id)}
                          disabled={isConnecting || !service.keyValue.trim()}
                          className="flex items-center gap-1.5 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:opacity-50 disabled:cursor-not-allowed transition-colors"
                        >
                          {isConnecting && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
                          {isConnecting ? "Connecting..." : (
                            <><Link2 className="h-3.5 w-3.5" /> Connect</>
                          )}
                        </button>
                      </div>
                    )}

                    {isConnected && (
                      <div className="flex items-center gap-2">
                        <div className="relative flex-1">
                          <input
                            type="password"
                            value="••••••••••••••••"
                            disabled
                            className="w-full rounded-lg border border-gray-200 bg-gray-50 px-3 py-2 pr-10 text-sm text-gray-500"
                          />
                        </div>
                        <button className="rounded-lg border border-gray-200 px-4 py-2 text-sm font-medium text-gray-600 hover:bg-gray-50 transition-colors">
                          Update
                        </button>
                        <button
                          onClick={() => handleDisconnect(service.id)}
                          className="flex items-center gap-1.5 rounded-lg border border-red-200 px-4 py-2 text-sm font-medium text-red-600 hover:bg-red-50 transition-colors"
                        >
                          <Unlink className="h-3.5 w-3.5" />
                          Disconnect
                        </button>
                      </div>
                    )}
                  </div>
                  );
                })}
              </div>
            </div>

            <div className="card p-6">
              <h3 className="text-lg font-semibold text-gray-900 mb-1">
                Environment
              </h3>
              <p className="text-sm text-gray-500 mb-4">
                Current system configuration
              </p>
              <div className="grid grid-cols-2 gap-4">
                <div className="rounded-lg bg-gray-50 p-3">
                  <p className="text-xs text-gray-500">API Base URL</p>
                  <p className="text-sm font-medium text-gray-900 mt-0.5">
                    {typeof window !== "undefined"
                      ? `${window.location.protocol}//${window.location.host}/api`
                      : "/api"}
                  </p>
                </div>
                <div className="rounded-lg bg-gray-50 p-3">
                  <p className="text-xs text-gray-500">Data Retention</p>
                  <p className="text-sm font-medium text-gray-900 mt-0.5">
                    90 days
                  </p>
                </div>
                <div className="rounded-lg bg-gray-50 p-3">
                  <p className="text-xs text-gray-500">Version</p>
                  <p className="text-sm font-medium text-gray-900 mt-0.5">
                    0.1.0
                  </p>
                </div>
                <div className="rounded-lg bg-gray-50 p-3">
                  <p className="text-xs text-gray-500">Last Sync</p>
                  <p className="text-sm font-medium text-gray-900 mt-0.5">
                    {currentTime || "Loading..."}
                  </p>
                </div>
              </div>
            </div>
          </div>
        )}

        {/* Notifications */}
        {activeSection === "notifications" && (
          <div className="card p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-1">
              Notification Preferences
            </h3>
            <p className="text-sm text-gray-500 mb-6">
              Control which alerts and updates you receive
            </p>

            <div className="space-y-4">
              <label className="flex items-center justify-between rounded-lg border border-gray-200 p-4 cursor-pointer hover:bg-gray-50 transition-colors">
                <div>
                  <p className="text-sm font-medium text-gray-900">
                    High Confidence Surge Alerts
                  </p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    Immediate notifications for &ge;80% confidence demand surges
                  </p>
                </div>
                <input
                  type="checkbox"
                  checked={notifSettings.highConfidenceAlerts}
                  onChange={(e) =>
                    setNotifSettings((s) => ({
                      ...s,
                      highConfidenceAlerts: e.target.checked,
                    }))
                  }
                  className="h-5 w-5 rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                />
              </label>

              <label className="flex items-center justify-between rounded-lg border border-gray-200 p-4 cursor-pointer hover:bg-gray-50 transition-colors">
                <div>
                  <p className="text-sm font-medium text-gray-900">
                    Medium Confidence Surge Alerts
                  </p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    Notifications for 50-79% confidence demand surges
                  </p>
                </div>
                <input
                  type="checkbox"
                  checked={notifSettings.mediumConfidenceAlerts}
                  onChange={(e) =>
                    setNotifSettings((s) => ({
                      ...s,
                      mediumConfidenceAlerts: e.target.checked,
                    }))
                  }
                  className="h-5 w-5 rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                />
              </label>

              <label className="flex items-center justify-between rounded-lg border border-gray-200 p-4 cursor-pointer hover:bg-gray-50 transition-colors">
                <div>
                  <p className="text-sm font-medium text-gray-900">
                    Daily Digest Email
                  </p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    End-of-day summary of all active forecasts and alerts
                  </p>
                </div>
                <input
                  type="checkbox"
                  checked={notifSettings.dailyDigest}
                  onChange={(e) =>
                    setNotifSettings((s) => ({
                      ...s,
                      dailyDigest: e.target.checked,
                    }))
                  }
                  className="h-5 w-5 rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                />
              </label>

              <label className="flex items-center justify-between rounded-lg border border-gray-200 p-4 cursor-pointer hover:bg-gray-50 transition-colors">
                <div>
                  <p className="text-sm font-medium text-gray-900">
                    Email Alerts
                  </p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    Receive critical alerts via email
                  </p>
                </div>
                <input
                  type="checkbox"
                  checked={notifSettings.emailAlerts}
                  onChange={(e) =>
                    setNotifSettings((s) => ({
                      ...s,
                      emailAlerts: e.target.checked,
                    }))
                  }
                  className="h-5 w-5 rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                />
              </label>
            </div>
          </div>
        )}

        {/* Forecast Defaults */}
        {activeSection === "forecast" && (
          <div className="card p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-1">
              Forecast Defaults
            </h3>
            <p className="text-sm text-gray-500 mb-6">
              Configure default forecasting behavior
            </p>

            <div className="space-y-6">
              <div>
                <label className="block text-sm font-medium text-gray-900 mb-2">
                  Default Forecast Horizon
                </label>
                <select
                  value={forecastSettings.defaultHorizon}
                  onChange={(e) =>
                    setForecastSettings((s) => ({
                      ...s,
                      defaultHorizon: e.target.value,
                    }))
                  }
                  className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-700 bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  <option value="7">7 days</option>
                  <option value="14">14 days</option>
                  <option value="30">30 days</option>
                  <option value="60">60 days</option>
                  <option value="90">90 days</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-900 mb-2">
                  Minimum Confidence Threshold
                </label>
                <select
                  value={forecastSettings.confidenceThreshold}
                  onChange={(e) =>
                    setForecastSettings((s) => ({
                      ...s,
                      confidenceThreshold: e.target.value,
                    }))
                  }
                  className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-700 bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  <option value="high">High only (&ge;80%)</option>
                  <option value="medium">Medium & above (&ge;50%)</option>
                  <option value="low">All confidence levels</option>
                </select>
              </div>

              <label className="flex items-center justify-between rounded-lg border border-gray-200 p-4 cursor-pointer hover:bg-gray-50 transition-colors">
                <div>
                  <p className="text-sm font-medium text-gray-900">
                    Auto-poll Signal Sources
                  </p>
                  <p className="text-xs text-gray-500 mt-0.5">
                    Automatically fetch news, weather, and social signals on a schedule
                  </p>
                </div>
                <input
                  type="checkbox"
                  checked={forecastSettings.autoPoll}
                  onChange={(e) =>
                    setForecastSettings((s) => ({
                      ...s,
                      autoPoll: e.target.checked,
                    }))
                  }
                  className="h-5 w-5 rounded border-gray-300 text-brand-600 focus:ring-brand-500"
                />
              </label>

              {forecastSettings.autoPoll && (
                <div>
                  <label className="block text-sm font-medium text-gray-900 mb-2">
                    Poll Interval (minutes)
                  </label>
                  <select
                    value={forecastSettings.pollInterval}
                    onChange={(e) =>
                      setForecastSettings((s) => ({
                        ...s,
                        pollInterval: e.target.value,
                      }))
                    }
                    className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-700 bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                  >
                    <option value="15">Every 15 minutes</option>
                    <option value="30">Every 30 minutes</option>
                    <option value="60">Every hour</option>
                    <option value="360">Every 6 hours</option>
                    <option value="1440">Once daily</option>
                  </select>
                </div>
              )}
            </div>
          </div>
        )}

        {/* Property Settings */}
        {activeSection === "property" && (
          <div className="card p-6">
            <h3 className="text-lg font-semibold text-gray-900 mb-1">
              Property Settings
            </h3>
            <p className="text-sm text-gray-500 mb-6">
              Manage default property configurations
            </p>

            <div className="space-y-6">
              <div>
                <label className="block text-sm font-medium text-gray-900 mb-2">
                  Default Property View
                </label>
                <select
                  className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-700 bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  <option value="all">All Properties</option>
                  <option value="individual">Individual Property View</option>
                </select>
              </div>

              <div>
                <label className="block text-sm font-medium text-gray-900 mb-2">
                  Measurement Units
                </label>
                <select
                  className="w-full rounded-lg border border-gray-200 px-3 py-2 text-sm text-gray-700 bg-white focus:border-brand-500 focus:outline-none focus:ring-1 focus:ring-brand-500"
                >
                  <option value="metric">Metric</option>
                  <option value="imperial">Imperial</option>
                </select>
              </div>

              <div className="rounded-lg bg-brand-50 p-4">
                <p className="text-sm text-brand-800">
                  <strong>Note:</strong> Property-specific settings can be
                  configured per property from the{" "}
                  <a
                    href="/properties"
                    className="underline font-medium hover:text-brand-900"
                  >
                    Properties page
                  </a>
                  .
                </p>
              </div>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}
