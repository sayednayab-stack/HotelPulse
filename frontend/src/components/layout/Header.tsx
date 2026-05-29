"use client";

import { Search, ChevronDown, Activity } from "lucide-react";
import { usePathname } from "next/navigation";
import { NotificationDropdown } from "@/components/ui/NotificationDropdown";

const pageTitles: Record<string, { title: string; subtitle: string }> = {
  "/": { title: "Dashboard", subtitle: "Overview of your properties and demand signals" },
  "/forecasts": { title: "Forecasts", subtitle: "Demand surge predictions and alerts" },
  "/signals": { title: "Signals", subtitle: "Real-time demand signals from multiple sources" },
  "/analytics": { title: "Analytics", subtitle: "Performance insights and trends" },
  "/alerts": { title: "Alerts", subtitle: "Active notifications and surge warnings" },
  "/settings": { title: "Settings", subtitle: "Configure your account and preferences" },
};

export function Header() {
  const pathname = usePathname();
  const page = pageTitles[pathname] ?? { title: "HotelPulse", subtitle: "" };

  const today = new Date().toLocaleDateString("en-IN", {
    weekday: "long",
    day: "numeric",
    month: "long",
    year: "numeric",
  });

  const openCommandPalette = () => {
    (window as any).__openCommandPalette?.();
  };

  return (
    <header className="flex h-16 items-center justify-between border-b border-gray-100 bg-white/95 backdrop-blur-sm px-6 gap-4 sticky top-0 z-30 shadow-[0_1px_0_0_rgb(229,231,235)]">
      {/* Left: Page title */}
      <div className="flex items-center gap-3 min-w-0">
        <div className="min-w-0 animate-slide-in">
          <h2 className="text-base font-semibold text-gray-900 leading-tight">{page.title}</h2>
          <p className="text-xs text-gray-400 truncate hidden sm:block">{today}</p>
        </div>
      </div>

      {/* Right: Search + Actions */}
      <div className="flex items-center gap-3 flex-shrink-0">
        {/* Search bar — click opens ⌘K palette */}
        <button
          onClick={openCommandPalette}
          className="relative hidden md:flex items-center h-8 w-56 rounded-lg border border-gray-200 bg-gray-50 px-3 text-sm text-gray-400 hover:border-brand-300 hover:bg-white hover:shadow-sm focus:outline-none transition-all duration-200 group"
        >
          <Search className="absolute left-3 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-gray-400 group-hover:text-brand-500 transition-colors duration-200" />
          <span className="ml-6 group-hover:text-gray-500 transition-colors duration-200">Search cities, signals…</span>
          <kbd className="absolute right-2.5 top-1/2 -translate-y-1/2 hidden lg:inline-flex h-4 items-center rounded border border-gray-200 bg-gray-100 px-1 text-[10px] font-medium text-gray-400 group-hover:bg-gray-200 transition-colors">
            ⌘K
          </kbd>
        </button>

        {/* Live indicator */}
        <div className="hidden sm:flex items-center gap-1.5 rounded-full border border-green-200 bg-green-50 px-2.5 py-1 hover:bg-green-100 transition-colors duration-200">
          <Activity className="h-3 w-3 text-green-600" />
          <span className="text-[11px] font-semibold text-green-700 uppercase tracking-wide">Live</span>
          <span className="relative flex h-1.5 w-1.5">
            <span className="absolute inline-flex h-full w-full rounded-full bg-green-400 animate-ping opacity-75" />
            <span className="relative inline-flex h-1.5 w-1.5 rounded-full bg-green-500" />
          </span>
        </div>

        {/* Notification dropdown */}
        <NotificationDropdown />

        {/* User avatar */}
        <button className="flex items-center gap-2.5 rounded-lg px-2 py-1.5 hover:bg-gray-50 hover:shadow-sm transition-all duration-200 active:scale-[0.98]">
          <div className="h-7 w-7 rounded-full bg-gradient-to-br from-brand-500 to-pulse-500 flex items-center justify-center text-xs font-bold text-white flex-shrink-0 shadow-sm group-hover:shadow-md transition-shadow">
            GM
          </div>
          <div className="hidden sm:block text-left">
            <p className="text-xs font-semibold text-gray-900 leading-tight">General Manager</p>
            <p className="text-[10px] text-gray-400">City Palace Hotel</p>
          </div>
          <ChevronDown className="h-3.5 w-3.5 text-gray-400 hidden sm:block transition-transform duration-200 group-hover:translate-y-0.5" />
        </button>
      </div>
    </header>
  );
}
