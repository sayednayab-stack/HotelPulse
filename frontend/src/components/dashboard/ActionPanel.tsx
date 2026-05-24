"use client";

import { RecommendedAction } from "@/types";
import { cn } from "@/lib/utils";
import {
  DollarSign,
  Users,
  DoorOpen,
  Package,
  HeartHandshake,
  CheckCircle2,
  Circle,
} from "lucide-react";
import { useState } from "react";

interface ActionPanelProps {
  actions: RecommendedAction[];
}

const categoryConfig: Record<string, { icon: any; label: string; color: string; bg: string }> = {
  pricing:       { icon: DollarSign,    label: "Pricing",       color: "text-red-600",    bg: "bg-red-50"    },
  staffing:      { icon: Users,         label: "Staffing",      color: "text-blue-600",   bg: "bg-blue-50"   },
  inventory:     { icon: DoorOpen,      label: "Inventory",     color: "text-green-600",  bg: "bg-green-50"  },
  supplies:      { icon: Package,       label: "Supplies",      color: "text-amber-600",  bg: "bg-amber-50"  },
  guest_service: { icon: HeartHandshake, label: "Guest Service", color: "text-purple-600", bg: "bg-purple-50" },
};

export function ActionPanel({ actions }: ActionPanelProps) {
  const [completed, setCompleted] = useState<Set<string>>(new Set());

  const toggle = (id: string) =>
    setCompleted((prev) => {
      const next = new Set(prev);
      next.has(id) ? next.delete(id) : next.add(id);
      return next;
    });

  if (!actions || actions.length === 0) {
    return (
      <div className="py-8 text-center">
        <div className="mx-auto w-12 h-12 rounded-xl bg-gray-100 flex items-center justify-center mb-3">
          <CheckCircle2 className="h-6 w-6 text-gray-300" />
        </div>
        <p className="text-sm font-medium text-gray-600">No pending actions</p>
        <p className="text-xs text-gray-400 mt-1">
          Actions appear when a surge forecast is generated
        </p>
      </div>
    );
  }

  const sorted = [...actions].sort((a, b) => a.priority - b.priority);
  const doneCount = sorted.filter((_, i) => completed.has(`a-${i}`)).length;
  const progress = Math.round((doneCount / sorted.length) * 100);

  return (
    <div className="space-y-3">
      {/* Progress header */}
      <div className="flex items-center justify-between text-xs mb-1">
        <span className="font-medium text-gray-600">
          {doneCount} of {sorted.length} done
        </span>
        <span className={cn("font-semibold", doneCount === sorted.length ? "text-green-600" : "text-gray-400")}>
          {progress}%
        </span>
      </div>
      <div className="h-1.5 w-full rounded-full bg-gray-100 overflow-hidden mb-3">
        <div
          className="h-full rounded-full bg-gradient-to-r from-brand-500 to-green-500 transition-all duration-500"
          style={{ width: `${progress}%` }}
        />
      </div>

      {/* Action items */}
      <div className="space-y-1.5">
        {sorted.map((action, i) => {
          const key = `a-${i}`;
          const cfg = categoryConfig[action.category];
          const Icon = cfg?.icon ?? CheckCircle2;
          const isDone = completed.has(key);

          return (
            <button
              key={key}
              onClick={() => toggle(key)}
              className={cn(
                "w-full flex items-start gap-3 rounded-lg border px-3 py-2.5 text-left transition-all duration-150",
                isDone
                  ? "border-green-200 bg-green-50"
                  : "border-gray-100 hover:border-gray-200 hover:bg-gray-50"
              )}
            >
              {isDone ? (
                <CheckCircle2 className="h-4 w-4 text-green-500 flex-shrink-0 mt-0.5" />
              ) : (
                <Circle className="h-4 w-4 text-gray-300 flex-shrink-0 mt-0.5" />
              )}
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-1.5 mb-0.5">
                  {cfg && (
                    <span className={cn("inline-flex items-center gap-1 rounded-full px-1.5 py-0.5 text-[10px] font-semibold", cfg.color, cfg.bg)}>
                      <Icon className="h-2.5 w-2.5" />
                      {cfg.label}
                    </span>
                  )}
                  <span className="text-[10px] font-bold text-gray-300">P{action.priority}</span>
                </div>
                <p className={cn("text-xs leading-snug", isDone ? "text-gray-400 line-through" : "text-gray-700")}>
                  {action.action_text}
                </p>
              </div>
            </button>
          );
        })}
      </div>
    </div>
  );
}
