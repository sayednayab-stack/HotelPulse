/**
 * websocket-context — shared WebSocket connection provider.
 *
 * Mount <WebSocketProvider> once in the app tree. Any component can use
 * the useWebSocket() hook to subscribe to messages or read connection
 * status — all through a single underlying WebSocket.
 *
 * Automatically persists signals received via "signals:new" to
 * localStorage so that data survives page refreshes.
 */

"use client";

import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useCallback,
  useState,
  type ReactNode,
} from "react";
import type { Signal } from "@/types";
import { sortSignalsByLatest } from "@/lib/utils";

// ── Constants ──────────────────────────────────────────────────────────

const WS_BASE =
  (process.env.NEXT_PUBLIC_WS_URL as string) ??
  "ws://localhost:8000/ws/signals";

const RECONNECT_DELAY_MS = 3000;
const PING_INTERVAL_MS = 25_000;

/** localStorage key for the signals cache. */
const SIGNALS_CACHE_KEY = "hp_signals_cache";
/** Max number of signals to keep in the local cache. */
const MAX_CACHED_SIGNALS = 200;

// ── Helpers ────────────────────────────────────────────────────────────

function readCache(): Signal[] {
  try {
    const raw = localStorage.getItem(SIGNALS_CACHE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? parsed : [];
  } catch {
    return [];
  }
}

function writeCache(signals: Signal[]) {
  try {
    localStorage.setItem(
      SIGNALS_CACHE_KEY,
      JSON.stringify(signals.slice(0, MAX_CACHED_SIGNALS)),
    );
  } catch {
    // localStorage might be full or disabled — silently ignore
  }
}

function mergeSignals(prev: Signal[], incoming: Signal[]): Signal[] {
  const existingIds = new Set(prev.map((s) => s.id));
  const fresh = incoming.filter((s) => !existingIds.has(s.id));
  if (fresh.length === 0) return prev;
  return sortSignalsByLatest([...fresh, ...prev]).slice(0, MAX_CACHED_SIGNALS);
}

// ── Types ──────────────────────────────────────────────────────────────

/** A raw message dispatched by the WebSocket provider. */
export interface WsMessage {
  type: string;
  data: unknown;
}

type MessageListener = (msg: WsMessage) => void;

interface WebSocketCtx {
  /** Whether the WebSocket is currently open. */
  isConnected: boolean;
  /**
   * Subscribe to all incoming WebSocket messages.
   * Returns an unsubscribe function.
   *
   * @example
   * useEffect(() => {
   *   return subscribe((msg) => {
   *     if (msg.type === "signals:new") handleSignals(msg.data);
   *   });
   * }, [subscribe]);
   */
  subscribe: (listener: MessageListener) => () => void;
  /**
   * Signals cached from "signals:new" WebSocket broadcasts and persisted
   * to localStorage so the UI can show data immediately on page load.
   */
  cachedSignals: Signal[];
}

// ── Context ────────────────────────────────────────────────────────────

const WebSocketContext = createContext<WebSocketCtx | null>(null);

// ── Provider ───────────────────────────────────────────────────────────

export function WebSocketProvider({ children }: { children: ReactNode }) {
  const [isConnected, setIsConnected] = useState(false);
  const [cachedSignals, setCachedSignals] = useState<Signal[]>(() => readCache());
  const listenersRef = useRef<Set<MessageListener>>(new Set());
  const wsRef = useRef<WebSocket | null>(null);
  const pingTimerRef = useRef<ReturnType<typeof setInterval> | null>(null);
  const reconnectTimerRef = useRef<ReturnType<typeof setTimeout> | null>(
    null,
  );
  const mountedRef = useRef(true);

  const subscribe = useCallback((listener: MessageListener) => {
    listenersRef.current.add(listener);
    return () => {
      listenersRef.current.delete(listener);
    };
  }, []);

  const cleanup = useCallback(() => {
    if (pingTimerRef.current) {
      clearInterval(pingTimerRef.current);
      pingTimerRef.current = null;
    }
    if (reconnectTimerRef.current) {
      clearTimeout(reconnectTimerRef.current);
      reconnectTimerRef.current = null;
    }
    if (wsRef.current) {
      wsRef.current.onopen = null;
      wsRef.current.onclose = null;
      wsRef.current.onmessage = null;
      wsRef.current.onerror = null;
      wsRef.current.close();
      wsRef.current = null;
    }
  }, []);

  const connect = useCallback(() => {
    if (!mountedRef.current) return;
    cleanup();

    const ws = new WebSocket(WS_BASE);
    wsRef.current = ws;

    ws.onopen = () => {
      if (!mountedRef.current) return;
      setIsConnected(true);

      // Send a ping every 25 s to keep the connection alive
      pingTimerRef.current = setInterval(() => {
        if (ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: "ping" }));
        }
      }, PING_INTERVAL_MS);
    };

    ws.onmessage = (event) => {
      if (!mountedRef.current) return;
      try {
        const msg: WsMessage = JSON.parse(event.data);

        // Persist signals to localStorage cache
        if (msg.type === "signals:new" && Array.isArray(msg.data)) {
          setCachedSignals((prev) => {
            const merged = mergeSignals(prev, msg.data as Signal[]);
            writeCache(merged);
            return merged;
          });
        }

        // Notify every subscriber — each one is responsible for
        // filtering by msg.type
        listenersRef.current.forEach((listener) => {
          try {
            listener(msg);
          } catch {
            // Swallow per-listener errors so one bad subscriber
            // doesn't break the rest
          }
        });
      } catch {
        // Ignore malformed messages
      }
    };

    ws.onclose = () => {
      if (!mountedRef.current) return;
      setIsConnected(false);
      if (pingTimerRef.current) {
        clearInterval(pingTimerRef.current);
        pingTimerRef.current = null;
      }
      // Auto-reconnect
      reconnectTimerRef.current = setTimeout(connect, RECONNECT_DELAY_MS);
    };

    ws.onerror = () => {
      // The onclose handler will fire next and trigger a reconnect
      ws.close();
    };
  }, [cleanup]);

  useEffect(() => {
    mountedRef.current = true;
    connect();

    return () => {
      mountedRef.current = false;
      cleanup();
    };
  }, [connect, cleanup]);

  return (
    <WebSocketContext.Provider value={{ isConnected, subscribe, cachedSignals }}>
      {children}
    </WebSocketContext.Provider>
  );
}

// ── Hook ───────────────────────────────────────────────────────────────

export function useWebSocket(): WebSocketCtx {
  const ctx = useContext(WebSocketContext);
  if (!ctx)
    throw new Error("useWebSocket must be used inside <WebSocketProvider>");
  return ctx;
}
