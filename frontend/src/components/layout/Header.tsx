"use client";

import { Search, Bell, ChevronDown, Activity } from "lucide-react";
import { useState } from "react";
import { usePathname } from "next/navigation";

const pageTitles: Record<string, { title: string; subtitle: string }> = {
  "/": { title: "Dashboard", subtitle: "Overview of your properties and demand signals" },
  "/forecasts": { title: "Forecasts", subtitle: "Demand surge predictions and alerts" },
  "/signals": { title: "Signals", subtitle: "Real-time demand signals from multiple sources" },
  "/properties": { title: "Properties", subtitle: "Manage your hotel portfolio" },
  "/analytics": { title: "Analytics", subtitle: "Performance insights and trends" },
  "/alerts": { title: "Alerts", subtitle: "Active notifications and surge warnings" },
  "/settings": { title: "Settings", subtitle: "Configure your account and preferences" },
};

export function Header() {
  const [searchValue, setSearchValue] = useState("");
  const pathname = usePathname();
  const page = pageTitles[pathname] ?? { title: "HotelPulse", subtitle: "" };

  const today = new Date().toLocaleDateString("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });

  return (
    <header className="flex h-16 items-center justify-between border-b border-gray-100 bg-white px-6 gap-4">
      {/* Left: Page title */}
      <div className="flex items-center gap-3 min-w-0">
        <div className="min-w-0">
          <h2 className="text-base font-semibold text-gray-900 leading-tight">{page.title}</h2>
          <p className="text-xs text-gray-400 truncate hidden sm:block">{today}</p>
        </div>
      </div>

      {/* Right: Search + Actions */}
      <div className="flex items-center gap-3 flex-shrink-0">
        {/* Search */}
        <div className="relative hidden md:block">
          <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-gray-400" />
          <input
            type="text"
            value={searchValue}
            onChange={(e) => setSearchValue(e.target.value)}
            placeholder="Search properties, cities…"
            className="h-8 w-56 rounded-lg border border-gray-200 bg-gray-50 pl-9 pr-3 text-sm text-gray-900 placeholder:text-gray-400 focus:border-brand-400 focus:bg-white focus:outline-none focus:ring-1 focus:ring-brand-400 transition-all"
          />
          <kbd className="absolute right-2.5 top-1/2 -translate-y-1/2 hidden lg:inline-flex h-4 items-center rounded border border-gray-200 bg-gray-100 px-1 text-[10px] font-medium text-gray-400">
            ⌘K
          </kbd>
        </div>

        {/* Live indicator */}
        <div className="hidden sm:flex items-center gap-1.5 rounded-full border border-green-200 bg-green-50 px-2.5 py-1">
          <Activity className="h-3 w-3 text-green-600" />
          <span className="text-[11px] font-semibold text-green-700 uppercase tracking-wide">Live</span>
          <span className="h-1.5 w-1.5 rounded-full bg-green-500 animate-pulse" />
        </div>

        {/* Notification bell */}
        <button className="relative rounded-lg p-2 text-gray-500 hover:bg-gray-100 transition-colors">
          <Bell className="h-4.5 w-4.5" size={18} />
          <span className="absolute top-1.5 right-1.5 flex h-2 w-2">
            <span className="animate-ping absolute inline-flex h-full w-full rounded-full bg-red-400 opacity-75" />
            <span className="relative inline-flex h-2 w-2 rounded-full bg-red-500" />
          </span>
        </button>

        {/* User avatar */}
        <button className="flex items-center gap-2.5 rounded-lg px-2 py-1.5 hover:bg-gray-50 transition-colors">
          <div className="h-7 w-7 rounded-full bg-gradient-to-br from-brand-500 to-pulse-500 flex items-center justify-center text-xs font-bold text-white flex-shrink-0 shadow-sm">
            GM
          </div>
          <div className="hidden sm:block text-left">
            <p className="text-xs font-semibold text-gray-900 leading-tight">General Manager</p>
            <p className="text-[10px] text-gray-400">City Palace Hotel</p>
          </div>
          <ChevronDown className="h-3.5 w-3.5 text-gray-400 hidden sm:block" />
        </button>
      </div>
    </header>
  );
}
