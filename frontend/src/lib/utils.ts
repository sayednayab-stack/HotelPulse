import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

/** Merge Tailwind classes safely */
export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

/** Format a percentage value */
export function formatPct(value: number, decimals: number = 0): string {
  return `${value >= 0 ? "+" : ""}${value.toFixed(decimals)}%`;
}

/** Format a date string nicely */
export function formatDate(dateStr: string): string {
  return new Date(dateStr).toLocaleDateString("en-IN", {
    weekday: "short",
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

/** Format an ISO datetime string as "25 May 2026 · 02:11 AM" */
export function formatDateTime(isoStr: string | undefined): string {
  if (!isoStr) return "—";
  const d = new Date(isoStr);
  if (isNaN(d.getTime())) return "—";
  const day = d.getDate().toString().padStart(2, "0");
  const month = d.toLocaleString("en-US", { month: "short" });
  const year = d.getFullYear();
  const time = d.toLocaleTimeString("en-US", { hour: "2-digit", minute: "2-digit", hour12: true });
  return `${day} ${month} ${year} · ${time}`;
}

/** Format a confidence level */
export function formatConfidence(level: string, pct: number): { label: string; color: string } {
  switch (level) {
    case "high":
      return { label: `High (${pct}%)`, color: "text-green-600 bg-green-50" };
    case "medium":
      return { label: `Medium (${pct}%)`, color: "text-yellow-600 bg-yellow-50" };
    case "low":
      return { label: `Low (${pct}%)`, color: "text-red-600 bg-red-50" };
    default:
      return { label: `${pct}%`, color: "text-gray-600 bg-gray-50" };
  }
}

/** Get a color class for occupancy percentage */
export function occupancyColor(pct: number): string {
  if (pct >= 85) return "text-green-600";
  if (pct >= 70) return "text-yellow-600";
  if (pct >= 55) return "text-orange-600";
  return "text-gray-600";
}

/** Get a badge color for signal category */
export function signalCategoryColor(category: string): string {
  const colors: Record<string, string> = {
    sports: "bg-blue-100 text-blue-800",
    festival: "bg-purple-100 text-purple-800",
    wedding: "bg-pink-100 text-pink-800",
    corporate: "bg-cyan-100 text-cyan-800",
    tourism: "bg-emerald-100 text-emerald-800",
    weather: "bg-amber-100 text-amber-800",
    social_media: "bg-rose-100 text-rose-800",
    infrastructure: "bg-slate-100 text-slate-800",
    geopolitical: "bg-red-100 text-red-800",
  };
  return colors[category] || "bg-gray-100 text-gray-800";
}
