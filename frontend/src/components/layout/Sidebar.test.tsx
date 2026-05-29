/**
 * Tests for the Sidebar alert notification badge.
 *
 * The badge shows the number of unread alerts. It is seeded from the
 * backend stats API, incremented by real-time alerts:new messages from
 * the WebSocket, and reset when the user navigates to /alerts.
 */

import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, act, within } from "@testing-library/react";
import { Sidebar } from "./Sidebar";

// ── Module-level mocks ────────────────────────────────────────────────
// These are hoisted by vitest before any imports in the test file.

const mockUsePathname = vi.fn(() => "/");

vi.mock("next/navigation", () => ({
  usePathname: () => mockUsePathname(),
}));

type WsMessage = { type: string; data: unknown };

/**
 * Captures the listener function that the Sidebar passes to
 * `useWebSocket().subscribe()`.  Tests call `fireAlertsNew` to simulate
 * incoming alerts:new messages.
 */
let capturedListener: ((msg: WsMessage) => void) | null = null;
const mockUnsubscribe = vi.fn();

vi.mock("@/lib/websocket-context", () => ({
  useWebSocket: () => ({
    subscribe: (listener: (msg: WsMessage) => void) => {
      capturedListener = listener;
      return mockUnsubscribe;
    },
    isConnected: false,
    cachedSignals: [],
  }),
}));

const mockStatsFn = vi.fn();

vi.mock("@/lib/api-client", () => ({
  api: {
    alerts: {
      stats: () => mockStatsFn(),
    },
  },
}));

// ── Test helpers ──────────────────────────────────────────────────────

function renderSidebar() {
  capturedListener = null;
  return render(<Sidebar />);
}

/**
 * Simulate receiving alerts:new messages via the WebSocket subscriber
 * that the Sidebar registered on mount.
 */
function fireAlertsNew(...alerts: unknown[]) {
  if (!capturedListener)
    throw new Error(
      "No WebSocket subscriber captured. Did the Sidebar mount?",
    );
  act(() => {
    capturedListener!({ type: "alerts:new", data: alerts });
  });
}

/**
 * Find the alert badge (if any) inside the Alerts sidebar link.
 * Returns `null` when no badge is rendered.
 */
function queryAlertBadge(): HTMLElement | null {
  const links = screen.getAllByRole("link");
  const alertsLink = links.find((l) => l.textContent?.includes("Alerts"));
  if (!alertsLink) return null;
  // The badge shows a numeric value or "99+", never the literal "Alerts"
  return within(alertsLink).queryByText(/^(?:\d+$|99\+)/) ?? null;
}

// ── Tests ─────────────────────────────────────────────────────────────

describe("Sidebar alert badge", () => {
  beforeEach(() => {
    capturedListener = null;
    mockUnsubscribe.mockClear();
    mockStatsFn.mockReset();
    mockUsePathname.mockReturnValue("/");
  });

  // -------------------------------------------------------------------
  // Initial state – seeded from backend stats
  // -------------------------------------------------------------------

  it("shows badge with count from initial API stats fetch", async () => {
    mockStatsFn.mockResolvedValue({ total_active: 7 });
    renderSidebar();

    // Use a unique value (7) to avoid colliding with the hardcoded
    // Forecasts badge (which is always "3")
    const badge = await screen.findByText("7");
    expect(badge).toBeInTheDocument();
    expect(mockStatsFn).toHaveBeenCalledTimes(1);
  });

  it("does not render a badge when the API returns 0 active alerts", async () => {
    mockStatsFn.mockResolvedValue({ total_active: 0 });
    renderSidebar();
    // Flush microtasks so the .then() callback runs
    await act(async () => {});
    expect(queryAlertBadge()).toBeNull();
  });

  it("starts at 0 and increments when the API call fails", async () => {
    mockStatsFn.mockRejectedValue(new Error("Network error"));
    renderSidebar();
    // Flush microtasks so the .catch() callback runs
    await act(async () => {});

    // No badge until a WebSocket message arrives (count is 0)
    expect(queryAlertBadge()).toBeNull();

    fireAlertsNew({ id: "a1", severity: "high" });
    expect(queryAlertBadge()?.textContent).toBe("1");
  });

  // -------------------------------------------------------------------
  // Real-time increment via WebSocket
  // -------------------------------------------------------------------

  it("increments badge count on alerts:new messages", async () => {
    mockStatsFn.mockResolvedValue({ total_active: 2 });
    renderSidebar();
    await screen.findByText("2");

    fireAlertsNew({ id: "a1", severity: "critical" });
    expect(queryAlertBadge()?.textContent).toBe("3");
  });

  it("increments by the number of alerts in a single message", async () => {
    mockStatsFn.mockResolvedValue({ total_active: 1 });
    renderSidebar();
    await screen.findByText("1");

    fireAlertsNew({ id: "a1" }, { id: "a2" }, { id: "a3" });
    expect(queryAlertBadge()?.textContent).toBe("4");
  });

  it("ignores alerts:new messages with an empty array", async () => {
    mockStatsFn.mockResolvedValue({ total_active: 5 });
    renderSidebar();
    await screen.findByText("5");

    fireAlertsNew(); // empty array — nothing to add
    expect(queryAlertBadge()?.textContent).toBe("5");
    expect(queryAlertBadge()).not.toBeNull();
  });

  it("caps displayed value at 99+", async () => {
    mockStatsFn.mockResolvedValue({ total_active: 98 });
    renderSidebar();
    await screen.findByText("98");

    // Add 5 more to push past 99
    fireAlertsNew(
      ...Array.from({ length: 5 }, (_, i) => ({ id: `a${i}` })),
    );
    expect(await screen.findByText("99+")).toBeInTheDocument();
  });

  // -------------------------------------------------------------------
  // Visibility based on current route
  // -------------------------------------------------------------------

  it("hides badge when already viewing the /alerts page", async () => {
    mockUsePathname.mockReturnValue("/alerts");
    mockStatsFn.mockResolvedValue({ total_active: 5 });
    renderSidebar();
    await act(async () => {});

    // Even though the API returned 5, the badge is hidden because
    // pathname === "/alerts"
    expect(queryAlertBadge()).toBeNull();
  });

  it("resets the badge to 0 after navigating to /alerts", async () => {
    mockStatsFn.mockResolvedValue({ total_active: 3 });
    const { rerender } = render(<Sidebar />);
    await screen.findByText("3");

    // Navigate to /alerts
    mockUsePathname.mockReturnValue("/alerts");
    rerender(<Sidebar />);
    await act(async () => {});

    expect(queryAlertBadge()).toBeNull();
  });

  it("re-shows badge when navigating away from /alerts and new alerts arrive", async () => {
    // Start on /alerts — no badge
    mockUsePathname.mockReturnValue("/alerts");
    mockStatsFn.mockResolvedValue({ total_active: 0 });
    const { rerender } = render(<Sidebar />);
    await act(async () => {});
    expect(queryAlertBadge()).toBeNull();

    // Navigate away to dashboard
    mockUsePathname.mockReturnValue("/");
    rerender(<Sidebar />);

    // New alerts arrive via WebSocket
    fireAlertsNew({ id: "a1", severity: "medium" });
    expect(queryAlertBadge()?.textContent).toBe("1");
  });

  // -------------------------------------------------------------------
  // Subscription lifecycle
  // -------------------------------------------------------------------

  it("unsubscribes from WebSocket messages on unmount", () => {
    mockStatsFn.mockResolvedValue({ total_active: 0 });
    const { unmount } = renderSidebar();
    unmount();

    expect(mockUnsubscribe).toHaveBeenCalledTimes(1);
  });

  it("ignores non-alert message types", async () => {
    mockStatsFn.mockResolvedValue({ total_active: 1 });
    renderSidebar();
    await screen.findByText("1");

    // Send a signals:new message — should NOT increment the alert badge
    const listener = capturedListener;
    if (!listener) throw new Error("No listener captured");
    act(() => {
      listener({ type: "signals:new", data: [{ id: "s1" }] });
    });

    // Badge should still show 1
    expect(screen.getByText("1")).toBeInTheDocument();
  });
});
