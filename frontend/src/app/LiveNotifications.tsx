/**
 * LiveNotifications — subscribes to the shared WebSocket connection and
 * shows a toast whenever the backend generates new alerts.
 *
 * Rendered once in the root Providers tree so notifications appear on
 * every page. Uses a single WebSocket via the shared context.
 */

"use client";

import { useEffect, useCallback, useRef } from "react";
import { useWebSocket } from "@/lib/websocket-context";
import { useToast } from "@/lib/toast-context";
import type { AlertItem } from "@/types";

export function LiveNotifications() {
  const { subscribe } = useWebSocket();
  const { addToast } = useToast();

  // Keep a stable ref to addToast so the subscription effect
  // doesn't re-run when addToast's identity changes.
  const addToastRef = useRef(addToast);
  addToastRef.current = addToast;

  const handleMessage = useCallback(
    (msg: { type: string; data: unknown }) => {
      if (msg.type !== "alerts:new" || !Array.isArray(msg.data)) return;

      const alerts = msg.data as AlertItem[];
      if (alerts.length === 0) return;

      const critical = alerts.filter((a) => a.severity === "critical");
      const high = alerts.filter((a) => a.severity === "high");
      const rest = alerts.length - critical.length - high.length;

      // Single comprehensive toast rather than one per alert
      if (critical.length > 0) {
        addToastRef.current({
          title: `🚨 ${critical.length} critical alert${critical.length > 1 ? "s" : ""} — immediate action required`,
          description: critical
            .map((a) => a.title.slice(0, 80))
            .slice(0, 2)
            .join(" · "),
          variant: "error",
          durationMs: 8000,
        });
      } else if (high.length > 0) {
        addToastRef.current({
          title: `⚠️ ${high.length} high-priority alert${high.length > 1 ? "s" : ""}`,
          description: high
            .map((a) => a.title.slice(0, 80))
            .slice(0, 2)
            .join(" · "),
          variant: "warning",
          durationMs: 6000,
        });
      } else {
        addToastRef.current({
          title: `${alerts.length} new alert${alerts.length > 1 ? "s" : ""} generated`,
          description:
            alerts.length <= 2
              ? alerts.map((a) => a.title.slice(0, 60)).join(" · ")
              : `${alerts[0].title.slice(0, 60)} and ${rest} more`,
          variant: "info",
          durationMs: 5000,
        });
      }
    },
    [],
  );

  useEffect(() => {
    return subscribe(handleMessage);
  }, [subscribe, handleMessage]);

  // This component renders nothing — it only manages side-effects.
  return null;
}
