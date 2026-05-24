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

const categoryConfig = {
  pricing: { icon: DollarSign, label: "Pricing", color: "text-red-600 bg-red-50" },
  staffing: { icon: Users, label: "Staffing", color: "text-blue-600 bg-blue-50" },
  inventory: { icon: DoorOpen, label: "Inventory", color: "text-green-600 bg-green-50" },
  supplies: { icon: Package, label: "Supplies", color: "text-amber-600 bg-amber-50" },
  guest_service: { icon: HeartHandshake, label: "Guest Service", color: "text-purple-600 bg-purple-50" },
};

export function ActionPanel({ actions }: ActionPanelProps) {
  const [completed, setCompleted] = useState<Set<string>>(new Set());

  const toggleComplete = (id: string) => {
    setCompleted((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  };

  if (!actions || actions.length === 0) {
    return (
      <div className="py-6 text-center">
        <CheckCircle2 className="mx-auto h-8 w-8 text-gray-300" />
        <p className="mt-2 text-sm text-gray-500">No pending actions</p>
        <p className="text-xs text-gray-400">
          Actions will appear when a surge forecast is generated
        </p>
      </div>
    );
  }

  return (
    <div className="space-y-2">
      {actions
        .sort((a, b) => a.priority - b.priority)
        .map((action, i) => {
          const config = categoryConfig[action.category];
          const Icon = config?.icon || CheckCircle2;
          const isDone = completed.has(`action-${i}`);

          return (
            <div
              key={i}
              className={cn(
                "flex items-start gap-3 rounded-lg border p-3 transition-all",
                isDone
                  ? "border-green-200 bg-green-50"
                  : "border-gray-200 hover:border-gray-300"
              )}
            >
              <button
                onClick={() => toggleComplete(`action-${i}`)}
                className="mt-0.5"
              >
                {isDone ? (
                  <CheckCircle2 className="h-4 w-4 text-green-500" />
                ) : (
                  <Circle className="h-4 w-4 text-gray-300 hover:text-gray-400" />
                )}
              </button>
              <div className="flex-1 min-w-0">
                <div className="flex items-center gap-2 mb-1">
                  {config && (
                    <span
                      className={cn(
                        "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-medium",
                        config.color
                      )}
                    >
                      <Icon className="h-3 w-3" />
                      {config.label}
                    </span>
                  )}
                  <span className="text-xs text-gray-400">
                    P{action.priority}
                  </span>
                </div>
                <p
                  className={cn(
                    "text-sm",
                    isDone ? "text-gray-400 line-through" : "text-gray-700"
                  )}
                >
                  {action.action_text}
                </p>
              </div>
            </div>
          );
        })}
    </div>
  );
}
