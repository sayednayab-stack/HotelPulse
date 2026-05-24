"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  TrendingUp,
  Radio,
  Building2,
  BarChart3,
  Settings,
  Bell,
  Zap,
} from "lucide-react";

const mainNav = [
  { href: "/", label: "Dashboard", icon: LayoutDashboard },
  { href: "/forecasts", label: "Forecasts", icon: TrendingUp, badge: "3", badgeColor: "bg-pulse-500" },
  { href: "/signals", label: "Signals", icon: Radio, live: true },
  { href: "/properties", label: "Properties", icon: Building2 },
  { href: "/analytics", label: "Analytics", icon: BarChart3 },
];

const bottomNav = [
  { href: "/alerts", label: "Alerts", icon: Bell, badge: "2", badgeColor: "bg-red-500" },
  { href: "/settings", label: "Settings", icon: Settings },
];

export function Sidebar() {
  const pathname = usePathname();

  return (
    <aside className="flex w-64 flex-col bg-white border-r border-gray-200 shadow-[1px_0_0_0_rgb(229,231,235)]">
      {/* Logo */}
      <div className="flex h-16 items-center gap-3 px-5 border-b border-gray-100">
        <div className="relative flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-brand-600 to-pulse-500 shadow-md">
          <Zap className="h-5 w-5 text-white" />
          <span className="absolute -top-0.5 -right-0.5 h-2.5 w-2.5 rounded-full bg-green-400 border-2 border-white" />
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
                  ? "bg-brand-50 text-brand-700"
                  : "text-gray-600 hover:bg-gray-50 hover:text-gray-900"
              )}
            >
              {/* Active left border indicator */}
              {isActive && (
                <span className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-5 rounded-r-full bg-brand-600" />
              )}
              <Icon
                className={cn(
                  "h-4.5 w-4.5 flex-shrink-0",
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
        <p className="section-label px-3 mb-2">System</p>

        {bottomNav.map((item) => {
          const isActive = pathname === item.href;
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              className={cn(
                "group relative flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium transition-all duration-150",
                isActive
                  ? "bg-brand-50 text-brand-700"
                  : "text-gray-600 hover:bg-gray-50 hover:text-gray-900"
              )}
            >
              {isActive && (
                <span className="absolute left-0 top-1/2 -translate-y-1/2 w-0.5 h-5 rounded-r-full bg-brand-600" />
              )}
              <Icon
                className={cn(
                  "flex-shrink-0",
                  isActive ? "text-brand-600" : "text-gray-400 group-hover:text-gray-600"
                )}
                size={18}
              />
              <span className="flex-1">{item.label}</span>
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
      </nav>

      {/* Footer status */}
      <div className="border-t border-gray-100 px-4 py-3">
        <div className="flex items-center gap-2.5 rounded-lg bg-green-50 px-3 py-2">
          <span className="h-2 w-2 rounded-full bg-green-500 animate-pulse-dot flex-shrink-0" />
          <div className="min-w-0">
            <p className="text-xs font-semibold text-green-800">All Systems Operational</p>
            <p className="text-[10px] text-green-600 truncate">5 signal sources active</p>
          </div>
        </div>
      </div>
    </aside>
  );
}
