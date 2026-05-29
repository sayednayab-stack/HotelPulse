/**
 * Toast notification system — lightweight, typed, with auto-dismiss.
 */

"use client";

import { createContext, useCallback, useContext, useRef, useState } from "react";
import { cn } from "@/lib/utils";
import { X, CheckCircle2, AlertTriangle, Info, AlertCircle, Sparkles } from "lucide-react";

// ── Types ──────────────────────────────────────────────────────────────

export type ToastVariant = "success" | "error" | "warning" | "info" | "brand";

export interface Toast {
  id: string;
  title: string;
  description?: string;
  variant: ToastVariant;
  durationMs: number;
}

interface ToastCtx {
  toasts: Toast[];
  addToast: (t: Omit<Toast, "id" | "durationMs"> & { durationMs?: number }) => string;
  dismissToast: (id: string) => void;
}

// ── Helpers ────────────────────────────────────────────────────────────

let _counter = 0;
const uid = () => `toast-${++_counter}-${Date.now()}`;

const DEFAULT_DURATION = 4000;

const iconMap: Record<ToastVariant, React.ElementType> = {
  success: CheckCircle2,
  error: AlertCircle,
  warning: AlertTriangle,
  info: Info,
  brand: Sparkles,
};

const variantStyles: Record<ToastVariant, string> = {
  success: "border-green-200 bg-green-50",
  error: "border-red-200 bg-red-50",
  warning: "border-amber-200 bg-amber-50",
  info: "border-blue-200 bg-blue-50",
  brand: "border-brand-200 bg-brand-50",
};

const iconStyles: Record<ToastVariant, string> = {
  success: "text-green-600",
  error: "text-red-600",
  warning: "text-amber-600",
  info: "text-blue-600",
  brand: "text-brand-600",
};

// ── Context ────────────────────────────────────────────────────────────

const ToastContext = createContext<ToastCtx | null>(null);

export function useToast() {
  const ctx = useContext(ToastContext);
  if (!ctx) throw new Error("useToast must be inside <ToastProvider>");
  return ctx;
}

// ── Provider ───────────────────────────────────────────────────────────

export function ToastProvider({ children }: { children: React.ReactNode }) {
  const [toasts, setToasts] = useState<Toast[]>([]);
  const timersRef = useRef<Map<string, ReturnType<typeof setTimeout>>>(new Map());

  const dismissToast = useCallback((id: string) => {
    const timer = timersRef.current.get(id);
    if (timer) {
      clearTimeout(timer);
      timersRef.current.delete(id);
    }
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const addToast = useCallback(
    (t: Omit<Toast, "id" | "durationMs"> & { durationMs?: number }) => {
      const id = uid();
      const duration = t.durationMs ?? DEFAULT_DURATION;
      const toast: Toast = { ...t, id, durationMs: duration };

      setToasts((prev) => [toast, ...prev]);

      if (duration > 0) {
        const timer = setTimeout(() => dismissToast(id), duration);
        timersRef.current.set(id, timer);
      }

      return id;
    },
    [dismissToast]
  );

  return (
    <ToastContext.Provider value={{ toasts, addToast, dismissToast }}>
      {children}

      {/* Toast container — fixed bottom-right */}
      <div
        className="fixed bottom-6 right-6 z-[9999] flex flex-col-reverse gap-2 max-w-sm w-full pointer-events-none"
        aria-live="polite"
        aria-label="Notifications"
      >
        {toasts.map((t) => {
          const Icon = iconMap[t.variant];
          return (
            <div
              key={t.id}
              className={cn(
                "pointer-events-auto flex items-start gap-3 rounded-xl border px-4 py-3 shadow-card-md animate-slide-up",
                variantStyles[t.variant]
              )}
              role="alert"
            >
              <Icon className={cn("h-5 w-5 flex-shrink-0 mt-0.5", iconStyles[t.variant])} />
              <div className="flex-1 min-w-0">
                <p className="text-sm font-semibold text-gray-900">{t.title}</p>
                {t.description && (
                  <p className="text-xs text-gray-600 mt-0.5">{t.description}</p>
                )}
              </div>
              <button
                onClick={() => dismissToast(t.id)}
                className="flex-shrink-0 rounded-lg p-1 text-gray-400 hover:text-gray-600 hover:bg-white/60 transition-colors"
                aria-label="Dismiss"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          );
        })}
      </div>
    </ToastContext.Provider>
  );
}
