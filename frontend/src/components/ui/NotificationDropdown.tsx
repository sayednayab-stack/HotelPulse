"use client";

import { useEffect, useRef, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { motion, AnimatePresence } from "framer-motion";
import { Bell, ShieldAlert, AlertTriangle, Info, Eye, ArrowRight, CheckCircle } from "lucide-react";
import { api } from "@/lib/api-client";
import { AlertItem, AlertStats } from "@/types";
import { formatDate } from "@/lib/utils";

interface NotificationDropdownProps {
  unreadCount?: number;
  className?: string;
}

const severityColors: Record<string, { dot: string; bg: string; border: string; icon: any }> = {
  critical: { dot: "bg-red-500", bg: "bg-red-50", border: "border-red-100", icon: ShieldAlert },
  high: { dot: "bg-amber-500", bg: "bg-amber-50", border: "border-amber-100", icon: AlertTriangle },
  medium: { dot: "bg-yellow-500", bg: "bg-yellow-50", border: "border-yellow-100", icon: Info },
  low: { dot: "bg-blue-500", bg: "bg-blue-50", border: "border-blue-100", icon: Info },
};

export function NotificationDropdown({ unreadCount = 0, className = "" }: NotificationDropdownProps) {
  const [open, setOpen] = useState(false);
  const [alerts, setAlerts] = useState<AlertItem[]>([]);
  const [stats, setStats] = useState<AlertStats | null>(null);
  const [loading, setLoading] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const buttonRef = useRef<HTMLButtonElement>(null);
  const router = useRouter();

  // Fetch initial badge count on mount so the bell shows a dot immediately
  useEffect(() => {
    api.alerts.stats().then(setStats).catch(() => {});
  }, []);

  // Fetch alerts when dropdown opens
  useEffect(() => {
    if (!open) return;
    setLoading(true);
    Promise.all([
      api.alerts.list({ page_size: 5 }).catch(() => ({ items: [] as AlertItem[] })),
      api.alerts.stats().catch(() => null),
    ]).then(([alertData, statsData]) => {
      setAlerts(alertData?.items?.slice(0, 5) ?? []);
      setStats(statsData);
      setLoading(false);
    });
  }, [open]);

  // Click outside to close
  useEffect(() => {
    if (!open) return;
    function handleClick(e: MouseEvent) {
      if (
        ref.current &&
        !ref.current.contains(e.target as Node) &&
        buttonRef.current &&
        !buttonRef.current.contains(e.target as Node)
      ) {
        setOpen(false);
      }
    }
    function handleEscape(e: KeyboardEvent) {
      if (e.key === "Escape") setOpen(false);
    }
    document.addEventListener("mousedown", handleClick);
    document.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleClick);
      document.removeEventListener("keydown", handleEscape);
    };
  }, [open]);

  const handleNavigate = useCallback(
    (path: string) => {
      setOpen(false);
      router.push(path);
    },
    [router]
  );

  return (
    <div className={`relative ${className}`} ref={ref}>
      {/* Bell button */}
      <button
        ref={buttonRef}
        onClick={() => setOpen((prev) => !prev)}
        className="relative rounded-lg p-2 text-gray-500 hover:bg-gray-100 hover:text-gray-700 hover:text-brand-600 transition-all duration-200 active:scale-95"
        aria-label={open ? "Close notifications" : "Open notifications"}
        aria-expanded={open}
      >
        <Bell className="h-4.5 w-4.5" size={18} />
        {(unreadCount > 0 || (stats?.total_active ?? 0) > 0) && (
          <span className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-red-500 px-1 text-[9px] font-bold text-white leading-none animate-scale-in">
            {Math.min(stats?.total_active ?? unreadCount, 99)}
          </span>
        )}
      </button>

      {/* Dropdown panel */}
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: -4, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -4, scale: 0.96 }}
            transition={{ duration: 0.15, ease: "easeOut" }}
            className="absolute right-0 top-full mt-2 w-80 sm:w-96 rounded-xl border border-gray-200 bg-white shadow-lg shadow-gray-200/30 overflow-hidden z-50 origin-top-right"
          >
            {/* Header */}
            <div className="flex items-center justify-between px-4 py-3 border-b border-gray-100">
              <div className="flex items-center gap-2">
                <Bell className="h-4 w-4 text-gray-500" />
                <span className="text-sm font-semibold text-gray-900">Notifications</span>
                {(stats?.total_active ?? 0) > 0 && (
                  <span className="flex h-5 min-w-5 items-center justify-center rounded-full bg-brand-100 px-1.5 text-[10px] font-bold text-brand-700">
                    {stats?.total_active}
                  </span>
                )}
              </div>
              <button
                onClick={() => setOpen(false)}
                className="rounded-md p-1 text-gray-400 hover:text-gray-600 hover:bg-gray-100 transition-all"
                aria-label="Close"
              >
                <ArrowRight className="h-3.5 w-3.5 rotate-180" />
              </button>
            </div>

            {/* Body */}
            <div className="max-h-80 overflow-y-auto">
              {loading ? (
                <div className="space-y-2 p-4">
                  {[...Array(3)].map((_, i) => (
                    <div key={i} className="flex gap-3">
                      <div className="h-8 w-8 rounded-lg shimmer shrink-0" />
                      <div className="flex-1 space-y-1.5">
                        <div className="h-3 w-3/4 rounded shimmer" />
                        <div className="h-2.5 w-1/2 rounded shimmer" />
                      </div>
                    </div>
                  ))}
                </div>
              ) : alerts.length > 0 ? (
                <div className="divide-y divide-gray-50">
                  {alerts.map((alert) => {
                    const sev = severityColors[alert.severity] ?? severityColors.medium;
                    const SevIcon = sev.icon;
                    return (
                      <button
                        key={alert.id}
                        onClick={() => handleNavigate("/alerts")}
                        className="flex gap-3 w-full px-4 py-3 text-left hover:bg-gray-50 transition-colors group"
                      >
                        <div className={`mt-0.5 flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${sev.bg} ${sev.border} border`}>
                          <SevIcon className={`h-4 w-4 ${sev.dot.replace("bg-", "text-")}`} />
                        </div>
                        <div className="min-w-0 flex-1">
                          <p className="text-xs font-medium text-gray-900 line-clamp-2 leading-snug">
                            {alert.title}
                          </p>
                          <div className="flex items-center gap-2 mt-1">
                            <span className={`inline-flex h-1.5 w-1.5 rounded-full ${sev.dot}`} />
                            <span className="text-[10px] font-medium text-gray-400 uppercase tracking-wide">
                              {alert.severity}
                              {alert.city && ` · ${alert.city}`}
                            </span>
                            <span className="text-[10px] text-gray-300">•</span>
                            <span className="text-[10px] text-gray-400">
                              {formatDate(alert.generated_at)}
                            </span>
                          </div>
                        </div>
                        {alert.expected_impact_pct && (
                          <div className="shrink-0 flex items-start">
                            <span className="inline-flex items-center rounded-md bg-brand-50 px-1.5 py-0.5 text-[10px] font-semibold text-brand-700">
                              +{alert.expected_impact_pct}%
                            </span>
                          </div>
                        )}
                      </button>
                    );
                  })}
                </div>
              ) : (
                <div className="py-10 text-center">
                  <div className="mx-auto mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-green-50">
                    <CheckCircle className="h-5 w-5 text-green-400" />
                  </div>
                  <p className="text-sm font-medium text-gray-900">All clear!</p>
                  <p className="text-xs text-gray-400 mt-0.5">No active alerts right now</p>
                </div>
              )}
            </div>

            {/* Footer */}
            <div className="border-t border-gray-100 px-4 py-2.5">
              <button
                onClick={() => handleNavigate("/alerts")}
                className="flex w-full items-center justify-center gap-1.5 rounded-lg py-2 text-xs font-semibold text-brand-600 hover:bg-brand-50 transition-colors"
              >
                <Eye className="h-3.5 w-3.5" />
                View All Alerts
              </button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
