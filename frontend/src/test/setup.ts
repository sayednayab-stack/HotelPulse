/**
 * Test setup for websocket-context tests.
 *
 * Provides a MockWebSocket that replaces the global WebSocket constructor
 * so we can simulate open/close/message events without a real backend.
 *
 * Usage in tests:
 *   const ws = MockWebSocket.latestInstance;
 *   ws.simulateOpen();
 *   ws.simulateMessage(JSON.stringify({ type: "signals:new", data: [...] }));
 *   ws.simulateClose();
 */

import "@testing-library/jest-dom/vitest";
import { vi, beforeEach, afterEach } from "vitest";

// ── Mock WebSocket ─────────────────────────────────────────────────────

interface WsEvent {
  type: string;
  data?: string;
  code?: number;
  reason?: string;
}

type WsEventListener = ((event: WsEvent) => void) | null;

/**
 * A controllable mock of the browser WebSocket API.
 *
 * Each time `new MockWebSocket(url)` is called, the instance is pushed
 * onto `instances`. The latest can be accessed via `latestInstance`
 * (convenient when a single connection is expected) or via `instances`
 * when testing reconnect scenarios.
 *
 * Ready-state constants (CONNECTING, OPEN, CLOSING, CLOSED) match the
 * browser WebSocket API values so consumer code can use them directly.
 */
export class MockWebSocket {
  static readonly CONNECTING = 0;
  static readonly OPEN = 1;
  static readonly CLOSING = 2;
  static readonly CLOSED = 3;

  static instances: MockWebSocket[] = [];

  /** Returns the most recently created instance, or undefined. */
  static get latestInstance(): MockWebSocket | undefined {
    return MockWebSocket.instances[MockWebSocket.instances.length - 1];
  }

  /** Clears all tracked instances. Call in afterEach / beforeEach. */
  static reset() {
    MockWebSocket.instances = [];
  }

  // ── WebSocket-compatible fields ──────────────────────────────────

  url: string;
  readyState: number;

  onopen: WsEventListener = null;
  onclose: WsEventListener = null;
  onmessage: WsEventListener = null;
  onerror: WsEventListener = null;

  // Mock connection tracking
  private _closed = false;

  constructor(url: string) {
    this.url = url;
    this.readyState = MockWebSocket.CONNECTING;
    MockWebSocket.instances.push(this);
  }

  // ── Mocked API ───────────────────────────────────────────────────

  close() {
    if (this._closed) return;
    this._closed = true;
    this.readyState = MockWebSocket.CLOSED;
  }

  send(_data: string) {
    // No-op — messages are injected via simulateMessage
  }

  // ── Test helpers ─────────────────────────────────────────────────

  /** Simulate the server accepting the connection. */
  simulateOpen() {
    if (this._closed) return;
    this.readyState = MockWebSocket.OPEN;
    this.onopen?.({ type: "open" } as WsEvent);
  }

  /** Simulate receiving a text message from the server. */
  simulateMessage(data: string) {
    if (this._closed) return;
    this.onmessage?.({ data, type: "message" } as unknown as MessageEvent);
  }

  /** Simulate the connection closing. */
  simulateClose(code = 1000, reason = "") {
    if (this._closed) return;
    this._closed = true;
    this.readyState = MockWebSocket.CLOSED;
    this.onclose?.({ type: "close", code, reason } as WsEvent);
  }

  /** Simulate a connection error (calls onerror + onclose). */
  simulateError() {
    if (this._closed) return;
    this.onerror?.({ type: "error" } as WsEvent);
    this.close();
    this.onclose?.({ type: "close", code: 1006, reason: "Connection error" } as WsEvent);
  }
}

// ── Environment ───────────────────────────────────────────────────────

// Set the WebSocket URL before any test imports resolve so that
// the WS_BASE constant in websocket-context.tsx picks up the test value.
process.env.NEXT_PUBLIC_WS_URL = "ws://test-host/ws/signals";

// ── Install global mock ───────────────────────────────────────────────

beforeEach(() => {
  MockWebSocket.reset();
  // Cast is safe — MockWebSocket matches the WebSocket interface
  globalThis.WebSocket = MockWebSocket as unknown as typeof WebSocket;
});

afterEach(() => {
  // Ensure no fake timers leak between tests
  vi.useRealTimers();
});
