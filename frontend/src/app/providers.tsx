/**
 * Client-side providers — wraps the app with ThemeProvider, ToastProvider,
 * and hosts the global ⌘K CommandPalette.
 */

"use client";

import { useEffect, useRef } from "react";
import { ToastProvider } from "@/lib/toast-context";
import { WebSocketProvider } from "@/lib/websocket-context";
import { CommandPalette, type CommandPaletteHandle } from "@/components/layout/CommandPalette";
import { LiveNotifications } from "./LiveNotifications";

export function Providers({ children }: { children: React.ReactNode }) {
  const cmdRef = useRef<CommandPaletteHandle>(null);

  // Expose the command palette toggle globally so Header/Sidebar can call it
  useEffect(() => {
    (window as any).__openCommandPalette = () => cmdRef.current?.toggle();
    return () => { delete (window as any).__openCommandPalette; };
  }, []);

  return (
    <ToastProvider>
      <WebSocketProvider>
        {children}
        <LiveNotifications />
      </WebSocketProvider>
      <CommandPalette ref={cmdRef} />
    </ToastProvider>
  );
}
