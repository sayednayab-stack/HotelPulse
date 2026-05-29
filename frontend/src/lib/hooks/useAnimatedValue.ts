"use client";

import { useEffect, useRef, useState } from "react";

/**
 * Smoothly animates a numeric value from its previous value to the new value
 * using `requestAnimationFrame` with a cubic ease-out easing function.
 *
 * Pass the target value in as `value` — the returned `animatedValue` will
 * glide from the previous displayed value toward the new target.
 *
 * @param value  The target value to animate toward (e.g. `city.demand_score`)
 * @param duration  Animation duration in ms (default 700)
 */
export function useAnimatedValue(value: number, duration: number = 700): number {
  const [displayValue, setDisplayValue] = useState(value);
  const animRef = useRef<number | null>(null);
  const fromRef = useRef(value);
  const currentRef = useRef(value);
  const targetRef = useRef(value);

  useEffect(() => {
    // Skip if the target hasn't actually changed
    if (value === targetRef.current) return;

    // Cancel any in-progress animation
    if (animRef.current !== null) {
      cancelAnimationFrame(animRef.current);
    }

    // Capture where we are *right now* as the starting point
    fromRef.current = currentRef.current;
    targetRef.current = value;
    const startTime = performance.now();
    const from = fromRef.current;
    const target = targetRef.current;
    const diff = target - from;

    const animate = (now: number) => {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      // Cubic ease-out: decelerates toward the target
      const eased = 1 - Math.pow(1 - progress, 3);
      const current = from + diff * eased;

      currentRef.current = current;
      setDisplayValue(current);

      if (progress < 1) {
        animRef.current = requestAnimationFrame(animate);
      } else {
        // Snap to exact target on completion (avoids floating-point drift)
        setDisplayValue(target);
        currentRef.current = target;
        animRef.current = null;
      }
    };

    animRef.current = requestAnimationFrame(animate);

    return () => {
      if (animRef.current !== null) {
        cancelAnimationFrame(animRef.current);
        animRef.current = null;
      }
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [value, duration]);

  return displayValue;
}
