/**
 * Tests for WebSocketProvider + useWebSocket hook.
 *
 * Covers:
 *   - Subscriber add / remove lifecycle
 *   - Broadcasting to multiple subscribers
 *   - Handling malformed messages gracefully
 *   - Auto-reconnection on connection close
 *   - Error recovery (onerror → close → reconnect)
 */

import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, act } from "@testing-library/react";
import { useEffect, type ReactNode } from "react";
import {
  WebSocketProvider,
  useWebSocket,
  type WsMessage,
} from "./websocket-context";
import { MockWebSocket } from "@/test/setup";

// The WS URL is set in src/test/setup.ts so it's available before any
// module-level code in websocket-context.tsx runs.
const WS_URL = "ws://test-host/ws/signals";

beforeEach(() => {
  // Reset the env in case a previous test modified it
  process.env.NEXT_PUBLIC_WS_URL = WS_URL;
});

afterEach(() => {
  vi.useRealTimers();
});

// ── Helpers ────────────────────────────────────────────────────────────

/** Renders an inert child inside the WebSocketProvider. */
function renderProvider(children?: ReactNode) {
  return render(
    <WebSocketProvider>
      {children ?? <div data-testid="default-child" />}
    </WebSocketProvider>,
  );
}

/**
 * A test consumer that subscribes with the given callback and exposes
 * connection state and cached signal count as data-testid attributes.
 */
function TestSubscriber({
  onMessage,
  label,
}: {
  onMessage: (msg: WsMessage) => void;
  label?: string;
}) {
  const { subscribe, isConnected, cachedSignals } = useWebSocket();

  useEffect(() => {
    return subscribe(onMessage);
  }, [subscribe, onMessage]);

  const id = label ?? "consumer";

  return (
    <div>
      <span data-testid={`${id}-connected`}>{isConnected ? "yes" : "no"}</span>
      <span data-testid={`${id}-cached`}>{cachedSignals.length}</span>
    </div>
  );
}

/** Simulate opening the WebSocket after the provider renders. */
async function connect() {
  const ws = MockWebSocket.latestInstance;
  if (!ws) throw new Error("No WebSocket instance created");
  await act(async () => {
    ws.simulateOpen();
  });
}

/** Simulate receiving a JSON message over the WebSocket. */
async function receive(msg: Record<string, unknown>) {
  const ws = MockWebSocket.latestInstance;
  if (!ws) throw new Error("No WebSocket instance created");
  await act(async () => {
    ws.simulateMessage(JSON.stringify(msg));
  });
}

// ── Tests ──────────────────────────────────────────────────────────────

// -----------------------------------------------------------------------
// Subscriber add / remove
// -----------------------------------------------------------------------

describe("subscriber lifecycle", () => {
  it("forwards received messages to the subscriber", async () => {
    const onMessage = vi.fn();
    renderProvider(<TestSubscriber onMessage={onMessage} />);
    await connect();

    await receive({ type: "signals:new", data: [{ id: "s1" }] });

    expect(onMessage).toHaveBeenCalledTimes(1);
    const msg = onMessage.mock.calls[0][0] as WsMessage;
    expect(msg.type).toBe("signals:new");
  });

  it("stops forwarding messages after the subscriber unsubscribes", async () => {
    const onMessage = vi.fn();
    const { rerender } = render(
      <WebSocketProvider>
        <TestSubscriber onMessage={onMessage} label="sub" />
      </WebSocketProvider>,
    );
    await connect();

    // Receive first message → called
    await receive({ type: "alerts:new", data: [] });
    expect(onMessage).toHaveBeenCalledTimes(1);

    // Unsubscribe by removing the consumer from the tree
    rerender(
      <WebSocketProvider>
        <div data-testid="no-subscriber" />
      </WebSocketProvider>,
    );

    // Receive another message → should NOT be called
    onMessage.mockClear();
    await receive({ type: "alerts:new", data: [] });
    expect(onMessage).not.toHaveBeenCalled();
  });
});

// -----------------------------------------------------------------------
// Broadcasting
// -----------------------------------------------------------------------

describe("broadcasting", () => {
  it("delivers messages to all active subscribers", async () => {
    const cb1 = vi.fn();
    const cb2 = vi.fn();

    render(
      <WebSocketProvider>
        <TestSubscriber onMessage={cb1} label="a" />
        <TestSubscriber onMessage={cb2} label="b" />
      </WebSocketProvider>,
    );
    await connect();

    await receive({ type: "weather:update", data: { temp: 32 } });

    expect(cb1).toHaveBeenCalledTimes(1);
    expect(cb2).toHaveBeenCalledTimes(1);
    expect(cb1.mock.calls[0][0].type).toBe("weather:update");
    expect(cb2.mock.calls[0][0].type).toBe("weather:update");
  });

  it("isolates subscriber errors — one bad listener doesn't break others", async () => {
    const goodCb = vi.fn();
    const badCb = vi.fn().mockImplementation(() => {
      throw new Error("boom");
    });

    render(
      <WebSocketProvider>
        <TestSubscriber onMessage={badCb} label="bad" />
        <TestSubscriber onMessage={goodCb} label="good" />
      </WebSocketProvider>,
    );
    await connect();

    await receive({ type: "test", data: null });

    // Both should have been called — the bad one's error is swallowed
    expect(badCb).toHaveBeenCalledTimes(1);
    expect(goodCb).toHaveBeenCalledTimes(1);
  });
});

// -----------------------------------------------------------------------
// Message parsing edge-cases
// -----------------------------------------------------------------------

describe("message parsing", () => {
  it("ignores malformed JSON without crashing subscribers", async () => {
    const onMessage = vi.fn();
    renderProvider(<TestSubscriber onMessage={onMessage} />);
    await connect();

    const ws = MockWebSocket.latestInstance!;
    await act(async () => {
      ws.simulateMessage("this is not json");
    });

    expect(onMessage).not.toHaveBeenCalled();

    // Subsequent valid messages should still work
    await receive({ type: "signals:new", data: [{ id: "s2" }] });
    expect(onMessage).toHaveBeenCalledTimes(1);
  });

  it("handles empty message data gracefully (null)", async () => {
    const onMessage = vi.fn();
    renderProvider(<TestSubscriber onMessage={onMessage} />);
    await connect();

    await receive({ type: "signals:new", data: null });

    expect(onMessage).toHaveBeenCalledTimes(1);
    expect(onMessage.mock.calls[0][0].data).toBeNull();
  });
});

// -----------------------------------------------------------------------
// Connection state
// -----------------------------------------------------------------------

describe("connection state", () => {
  it("reports disconnected before WebSocket opens", async () => {
    renderProvider(<TestSubscriber onMessage={vi.fn()} label="state" />);
    // Don't call connect() — the WS is still CONNECTING
    expect(screen.getByTestId("state-connected").textContent).toBe("no");
  });

  it("reports connected after WebSocket opens", async () => {
    renderProvider(<TestSubscriber onMessage={vi.fn()} label="state" />);
    await connect();
    expect(screen.getByTestId("state-connected").textContent).toBe("yes");
  });

  it("reports disconnected after WebSocket closes", async () => {
    renderProvider(<TestSubscriber onMessage={vi.fn()} label="state" />);
    await connect();

    const ws = MockWebSocket.latestInstance!;
    await act(async () => {
      ws.simulateClose();
    });

    expect(screen.getByTestId("state-connected").textContent).toBe("no");
  });
});

// -----------------------------------------------------------------------
// Reconnection
// -----------------------------------------------------------------------

describe("reconnection", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  it("reconnects after the WebSocket closes", async () => {
    renderProvider(<TestSubscriber onMessage={vi.fn()} />);
    await connect();

    // Track the first instance
    const firstWs = MockWebSocket.latestInstance!;
    expect(MockWebSocket.instances.length).toBe(1);

    // Close the connection
    await act(async () => {
      firstWs.simulateClose();
    });

    // Advance time past RECONNECT_DELAY_MS (3000)
    await act(async () => {
      vi.advanceTimersByTime(3200);
    });

    // A new WebSocket instance should have been created
    expect(MockWebSocket.instances.length).toBe(2);
    const secondWs = MockWebSocket.latestInstance!;
    expect(secondWs).not.toBe(firstWs);
    expect(secondWs.url).toBe(WS_URL);
  });

  it("reconnects after a WebSocket error", async () => {
    renderProvider(<TestSubscriber onMessage={vi.fn()} />);
    await connect();

    expect(MockWebSocket.instances.length).toBe(1);
    const ws = MockWebSocket.latestInstance!;

    // Simulate an error
    await act(async () => {
      ws.simulateError();
    });

    // Advance past reconnect delay
    await act(async () => {
      vi.advanceTimersByTime(3200);
    });

    expect(MockWebSocket.instances.length).toBe(2);
  });

  it("multiple close events do not trigger multiple reconnections", async () => {
    renderProvider(<TestSubscriber onMessage={vi.fn()} />);
    await connect();

    const ws = MockWebSocket.latestInstance!;

    // Close twice
    await act(async () => {
      ws.simulateClose();
    });
    await act(async () => {
      ws.simulateClose(); // second close is a no-op (already closed)
    });

    await act(async () => {
      vi.advanceTimersByTime(3200);
    });

    // Should have created exactly one new connection
    expect(MockWebSocket.instances.length).toBe(2);
  });
});

// -----------------------------------------------------------------------
// signals:new → localStorage cache
// -----------------------------------------------------------------------

describe("signal caching", () => {
  beforeEach(() => {
    localStorage.clear();
  });

  it("caches signals:new messages and exposes them via cachedSignals", async () => {
    let cachedLen = -1;

    function CacheReader() {
      const { cachedSignals } = useWebSocket();
      cachedLen = cachedSignals.length;
      return null;
    }

    render(
      <WebSocketProvider>
        <CacheReader />
      </WebSocketProvider>,
    );
    await connect();

    expect(cachedLen).toBe(0);

    await receive({
      type: "signals:new",
      data: [{ id: "a", category: "sports", title: "Match", country: "IN" }],
    });

    expect(cachedLen).toBe(1);
  });

  it("only caches signals:new messages (ignores other types)", async () => {
    let cachedLen = -1;

    function CacheReader() {
      const { cachedSignals } = useWebSocket();
      cachedLen = cachedSignals.length;
      return null;
    }

    render(
      <WebSocketProvider>
        <CacheReader />
      </WebSocketProvider>,
    );
    await connect();

    // Send a non-signals message
    await receive({ type: "alerts:new", data: [] });

    // cachedSignals should remain empty
    expect(cachedLen).toBe(0);
  });
});
