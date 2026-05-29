"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState, useEffect } from "react";
import { cn } from "@/lib/utils";
import { useWebSocket } from "@/lib/websocket-context";
import { api } from "@/lib/api-client";

import {
  LayoutDashboard,
  TrendingUp,
  Radio,
  BarChart3,
  Settings,
  Bell,
  Zap,
  Command,
} from "lucide-react";

const mainNav = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/intelligence", label: "Intelligence", icon: Zap },
  { href: "/forecasts", label: "Forecasts", icon: TrendingUp, badge: "3", badgeColor: "bg-pulse-500" },
  { href: "/signals", label: "Signals", icon: Radio, live: true },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
];

const bottomNav = [
  { href: "/alerts", label: "Alerts", icon: Bell, badgeColor: "bg-red-500" },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();
  const { subscribe } = useWebSocket();
  const [unreadAlerts, setUnreadAlerts] = useState(0);

  // ── Unread alert badge ────────────────────────────────────────────
  // Fetch the current active alert count from the backend on mount
  useEffect(() => {
    api.alerts
      .stats()
      .then((stats) => {
        if (stats?.total_active > 0) setUnreadAlerts(stats.total_active);
      })
      .catch(() => {
        /* backend unavailable — start at 0 */
      });
  }, []);

  // Subscribe to real-time alerts:new messages from WebSocket
  useEffect(() => {
    return subscribe((msg) => {
      if (msg.type !== "alerts:new") return;
      const data = msg.data;
      if (!Array.isArray(data) || data.length === 0) return;
      setUnreadAlerts((prev) => prev + data.length);
    });
  }, [subscribe]);

  // Reset badge when navigating to the alerts page
  useEffect(() => {
    if (pathname === "/alerts") {
      setUnreadAlerts(0);
    }
  }, [pathname]);

  const handleCmdK = () => {
    (window as any).__openCommandPalette?.();
  };

  return (
    <aside className="flex w-64 flex-col bg-white border-r border-gray-200 shadow-[1px_0_0_0_rgb(229,231,235)] relative">
      {/* Logo */}
      <div className="flex h-16 items-center gap-3 px-5 border-b border-gray-100">
        <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-pulse-500 shadow-md group">
          <Zap className="h-5 w-5 text-white transition-transform duration-300 group-hover:scale-110" />
          <span className="absolute -top-0.5 -right-0.5 h-2.5 w-2.5 rounded-full bg-green-400 border-2 border-white animate-breathe" />
        </div>
        <div>
          <h1 className="text-base font-bold text-gray-900 leading-tight">HotelPulse</h1>
          <p className="text-[10px] font-medium text-gray-400 uppercase tracking-wider">Predictive Intelligence</p>
        </div>
      </div>

      {/* Main Navigation */}
      <nav className="flex-1 px-3 py-5 space-y-0.5 overflow-y-auto">
        <p className="section-label px-3 mb-2">Navigation</p>
        {mainNav.map((item) => {
          const isActive = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-150",
                isActive
                  ? "bg-brand-50 text-brand-700 shadow-sm"
                  : "text-gray-600 hover:bg-gray-50 hover:text-gray-900 hover:shadow-sm"
              )}
            >
              {/* Active left border indicator */}
              {isActive && (
                <span className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-5 rounded-r-full bg-brand-600 animate-scale-in" />
              )}
              <Icon
                className={cn(
                  "h-4.5 w-4.5 flex-shrink-0 transition-transform duration-200 group-hover:scale-110",
                  isActive ? "text-brand-600" : "text-gray-400 group-hover:text-gray-600"
                )}
                size={18}
              />
              <span className="flex-1">{item.label}</span>

              {/* Live dot */}
              {item.live && (
                <span className="flex items-center gap-1 text-[10px] font-semibold text-green-600 uppercase tracking-wide">
                  <span className="h-1.5 w-1.5 rounded-full bg-green-500 animate-pulse-dot" />
                  Live
                </span>
              )}

              {/* Badge */}
              {item.badge && (
                <span
                  className={cn(
                    "flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[11px] font-bold text-white",
                    item.badgeColor
                  )}
                >
                  {item.badge}
                </span>
              )}
            </Link>
          );
        })}

        {/* Divider */}
        <div className="my-4 border-t border-gray-100" />
        <p className="section-label px-3 mb-2">System</p>          {bottomNav.map((item) => {
          const isActive = pathname === item.href;
          const Icon = item.icon;

          // Compute badge: only show for the Alerts item when there are unread alerts
          // and we're not already viewing the alerts page
          const isAlerts = item.href === "/alerts";
          const showBadge = isAlerts && unreadAlerts > 0 && pathname !== "/alerts";
          const badgeLabel = isAlerts && unreadAlerts > 99 ? "99+" : String(unreadAlerts);

          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-150",
                isActive
                  ? "bg-brand-50 text-brand-700 shadow-sm"
                  : "text-gray-600 hover:bg-gray-50 hover:text-gray-900 hover:shadow-sm"
              )}
            >
              {isActive && (
                <span className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-5 rounded-r-full bg-brand-600 animate-scale-in" />
              )}
              <Icon
                className={cn(
                  "flex-shrink-0 transition-transform duration-200 group-hover:scale-110",
                  isActive ? "text-brand-600" : "text-gray-400 group-hover:text-gray-600"
                )}
                size={18}
              />
              <span className="flex-1">{item.label}</span>
              {showBadge && (
                <span
                  className={cn(
                    "flex h-5 min-w-5 items-center justify-center rounded-full px-1.5 text-[11px] font-bold text-white animate-fade-in",
                    item.badgeColor
                  )}
                >
                  {badgeLabel}
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* Footer actions */}
      <div className="border-t border-gray-100 px-3 py-3 space-y-2">
        {/* System status */}
        <div className="flex items-center gap-2.5 rounded-lg bg-gradient-to-r from-green-50 to-emerald-50/80 px-3 py-2.5 ring-1 ring-green-100/50">
          <span className="relative flex h-2.5 w-2.5 flex-shrink-0">
            <span className="absolute inline-flex h-full w-full rounded-full bg-green-400 animate-ping opacity-75" />
            <span className="relative inline-flex h-2.5 w-2.5 rounded-full bg-green-500" />
          </span>
          <div className="min-w-0">
            <p className="text-xs font-semibold text-green-800">All Systems Operational</p>
            <p className="text-[10px] text-green-600 truncate">5 signal sources active</p>
          </div>
        </div>

        {/* Action row: command palette */}
        <div className="flex items-center gap-1">
          <button
            onClick={handleCmdK}
            className="flex flex-1 items-center gap-2 rounded-lg px-3 py-2 text-xs font-medium text-gray-500 hover:text-gray-700 hover:bg-gray-50 hover:shadow-sm transition-all duration-150"
          >
            <Command className="h-3.5 w-3.5" />
            <span>Commands</span>
            <kbd className="ml-auto text-[10px] text-gray-400 bg-gray-100 rounded px-1.5 py-0.5 group-hover:bg-gray-200 transition-colors">
              ⌘K
            </kbd>
          </button>
        </div>
      </div>
    </aside>
  );
}
