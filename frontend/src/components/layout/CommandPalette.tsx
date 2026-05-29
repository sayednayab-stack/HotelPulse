/**
 * CommandPalette — ⌘K / Ctrl+K quick-action launcher.
 * Search properties, navigate pages, trigger actions.
 */

"use client";

import {
  forwardRef,
  useCallback,
  useEffect,
  useImperativeHandle,
  useRef,
  useState,
} from "react";
import { useRouter } from "next/navigation";
import { cn } from "@/lib/utils";
import {
  LayoutDashboard,
  TrendingUp,
  Radio,
  BarChart3,
  Bell,
  Settings,
  Zap,
  Search,
  ArrowRight,
  Loader2,
  Hash,
  Command,
} from "lucide-react";

// ── Types ──────────────────────────────────────────────────────────────

interface CmdGroup {
  label: string;
  items: CmdItem[];
}

interface CmdItem {
  id: string;
  label: string;
  description?: string;
  icon: React.ElementType;
  shortcut?: string;
  onSelect: () => void;
}

export interface CommandPaletteHandle {
  open: () => void;
  close: () => void;
  toggle: () => void;
}

// ── Component ──────────────────────────────────────────────────────────

export const CommandPalette = forwardRef<CommandPaletteHandle>(
  function CommandPalette(_props, ref) {
    const router = useRouter();
    const inputRef = useRef<HTMLInputElement>(null);
    const listRef = useRef<HTMLDivElement>(null);
    const [open, setOpen] = useState(false);
    const [query, setQuery] = useState("");
    const [activeIdx, setActiveIdx] = useState(0);

    // Expose open/close/toggle to parent via ref
    useImperativeHandle(
      ref,
      () => ({
        open: () => { setOpen(true); setQuery(""); setActiveIdx(0); },
        close: () => setOpen(false),
        toggle: () => setOpen((prev) => { if (!prev) { setQuery(""); setActiveIdx(0); } return !prev; }),
      }),
      []
    );

    // Global ⌘K / Ctrl+K listener
    useEffect(() => {
      const handler = (e: KeyboardEvent) => {
        if ((e.metaKey || e.ctrlKey) && e.key === "k") {
          e.preventDefault();
          setOpen((prev) => {
            if (!prev) { setQuery(""); setActiveIdx(0); }
            return !prev;
          });
        }
        if (e.key === "Escape" && open) {
          setOpen(false);
        }
      };
      document.addEventListener("keydown", handler);
      return () => document.removeEventListener("keydown", handler);
    }, [open]);

    // Focus input when opened
    useEffect(() => {
      if (open) {
        // Small delay so the DOM renders first
        requestAnimationFrame(() => inputRef.current?.focus());
      }
    }, [open]);

    // Build command groups
    const allGroups: CmdGroup[] = buildCommands(router);

    // Filter by query
    const q = query.toLowerCase().trim();
    const filteredGroups = q
      ? allGroups
          .map((g) => ({
            ...g,
            items: g.items.filter(
              (i) =>
                i.label.toLowerCase().includes(q) ||
                i.description?.toLowerCase().includes(q)
            ),
          }))
          .filter((g) => g.items.length > 0)
      : allGroups;

    // Flatten for keyboard navigation
    const flatItems = filteredGroups.flatMap((g) => g.items);

    const activeItem = flatItems[activeIdx];

    const handleKeyDown = useCallback(
      (e: React.KeyboardEvent) => {
        if (e.key === "ArrowDown") {
          e.preventDefault();
          setActiveIdx((prev) => Math.min(prev + 1, flatItems.length - 1));
        } else if (e.key === "ArrowUp") {
          e.preventDefault();
          setActiveIdx((prev) => Math.max(prev - 1, 0));
        } else if (e.key === "Enter" && activeItem) {
          e.preventDefault();
          setOpen(false);
          activeItem.onSelect();
        }
      },
      [flatItems, activeItem]
    );

    // Scroll active item into view
    useEffect(() => {
      if (!listRef.current || activeIdx < 0) return;
      const el = listRef.current.children[activeIdx] as HTMLElement | undefined;
      el?.scrollIntoView({ block: "nearest" });
    }, [activeIdx]);

    if (!open) return null;

    return (
      <div
        className="fixed inset-0 z-[9998] flex items-start justify-center pt-[12vh] bg-black/40 backdrop-blur-sm animate-fade-in"
        onClick={(e) => { if (e.target === e.currentTarget) setOpen(false); }}
      >
        <div className="w-full max-w-lg rounded-2xl bg-white shadow-2xl border border-gray-200 overflow-hidden animate-scale-in">
          {/* Search input */}
          <div className="flex items-center gap-3 border-b border-gray-100 px-5 py-3">
            <Search className="h-5 w-5 text-gray-400 flex-shrink-0" />
            <input
              ref={inputRef}
              type="text"
              value={query}
              onChange={(e) => { setQuery(e.target.value); setActiveIdx(0); }}
              onKeyDown={handleKeyDown}
              placeholder="Search pages, properties, or type a command…"
              className="flex-1 bg-transparent text-sm text-gray-900 placeholder:text-gray-400 focus:outline-none"
            />
            <kbd className="hidden sm:inline-flex h-5 items-center gap-0.5 rounded border border-gray-200 bg-gray-50 px-1.5 text-[10px] font-medium text-gray-400">
              <Command className="h-2.5 w-2.5" />
              K
            </kbd>
          </div>

          {/* Results */}
          <div
            ref={listRef}
            className="max-h-72 overflow-y-auto px-2 py-2 space-y-1"
          >
            {filteredGroups.length === 0 ? (
              <div className="py-10 text-center">
                <Hash className="mx-auto h-8 w-8 text-gray-200 mb-2" />
                <p className="text-sm font-medium text-gray-500">No results for &ldquo;{query}&rdquo;</p>
                <p className="text-xs text-gray-400 mt-1">Try a different search term</p>
              </div>
            ) : (
              filteredGroups.map((group, gi) => (
                <div key={group.label}>
                  <p className="px-3 py-1.5 text-[11px] font-semibold uppercase tracking-wider text-gray-400">
                    {group.label}
                  </p>
                  {group.items.map((item) => {
                    const idx = flatItems.indexOf(item);
                    const Icon = item.icon;
                    const isActive = idx === activeIdx;
                    return (
                      <button
                        key={item.id}
                        onMouseEnter={() => setActiveIdx(idx)}
                        onClick={() => { setOpen(false); item.onSelect(); }}
                        className={cn(
                          "flex w-full items-center gap-3 rounded-lg px-3 py-2.5 text-left transition-colors",
                          isActive ? "bg-brand-50 text-brand-700" : "text-gray-700 hover:bg-gray-50"
                        )}
                      >
                        <Icon
                          className={cn(
                            "h-4 w-4 flex-shrink-0",
                            isActive ? "text-brand-600" : "text-gray-400"
                          )}
                        />
                        <div className="flex-1 min-w-0">
                          <p className="text-sm font-medium">{item.label}</p>
                          {item.description && (
                            <p className="text-xs text-gray-400 truncate">{item.description}</p>
                          )}
                        </div>
                        <ArrowRight
                          className={cn(
                            "h-3.5 w-3.5 flex-shrink-0 transition-opacity",
                            isActive ? "opacity-100 text-brand-500" : "opacity-0"
                          )}
                        />
                      </button>
                    );
                  })}
                </div>
              ))
            )}
          </div>

          {/* Footer */}
          <div className="border-t border-gray-100 px-4 py-2.5 flex items-center gap-4 text-[11px] text-gray-400">
            <span><kbd className="font-medium text-gray-500">↑↓</kbd> Navigate</span>
            <span><kbd className="font-medium text-gray-500">↵</kbd> Open</span>
            <span><kbd className="font-medium text-gray-500">Esc</kbd> Close</span>
          </div>
        </div>
      </div>
    );
  }
);

// ── Command builder ────────────────────────────────────────────────────

function buildCommands(router: ReturnType<typeof useRouter>): CmdGroup[] {
  return [
    {
      label: "Pages",
      items: [
        { id: "nav-dash", label: "Dashboard", description: "Overview and key metrics", icon: LayoutDashboard, onSelect: () => router.push("/") },
        { id: "nav-forecasts", label: "Forecasts", description: "Demand surge predictions", icon: TrendingUp, onSelect: () => router.push("/forecasts") },
        { id: "nav-signals", label: "Signals", description: "Real-time demand signals", icon: Radio, onSelect: () => router.push("/signals") },
        { id: "nav-analytics", label: "Analytics", description: "Performance insights", icon: BarChart3, onSelect: () => router.push("/analytics") },
        { id: "nav-alerts", label: "Alerts", description: "Active notifications", icon: Bell, onSelect: () => router.push("/alerts") },
        { id: "nav-settings", label: "Settings", description: "Configuration", icon: Settings, onSelect: () => router.push("/settings") },
      ],
    },
    {
      label: "Actions",
      items: [
        { id: "act-signals", label: "Go to Signals Page", description: "View and monitor signal sources", icon: Radio, onSelect: () => router.push("/signals") },
        { id: "act-gen-forecast", label: "Generate Forecast", description: "Run ML pipeline", icon: Zap, shortcut: "⌘F", onSelect: () => router.push("/forecasts") },
      ],
    },
  ];
}
