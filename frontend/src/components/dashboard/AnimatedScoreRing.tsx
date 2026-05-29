"use client";

import { useAnimatedValue } from "@/lib/hooks/useAnimatedValue";

interface AnimatedScoreRingProps {
  score: number;
  maxScore?: number;
  color: string;
  size?: number;           // w/h in rem (e.g. 12 → w-12 h-12)
  strokeWidth?: number;    // SVG stroke width
  duration?: number;       // animation duration in ms
  className?: string;
}

export function AnimatedScoreRing({
  score,
  maxScore = 100,
  color,
  size = 12,
  strokeWidth = 2.5,
  duration = 700,
  className = "",
}: AnimatedScoreRingProps) {
  const animated = useAnimatedValue(score, duration);
  const circumference = 2 * Math.PI * 15.5; // r=15.5 → ~97.39
  const strokeLen = (animated / maxScore) * circumference;
  const remainder = circumference - strokeLen;

  const sizePx = size * 4; // Tailwind rem → px: 12 → 48px, 14 → 56px

  return (
    <div
      className={`relative flex-shrink-0 ${className}`}
      style={{ width: sizePx, height: sizePx }}
    >
      <svg
        className="-rotate-90"
        style={{ width: sizePx, height: sizePx }}
        viewBox="0 0 36 36"
      >
        {/* Background track */}
        <circle
          cx="18" cy="18" r="15.5"
          fill="none" stroke="#e5e7eb" strokeWidth={strokeWidth}
        />
        {/* Active arc */}
        <circle
          cx="18" cy="18" r="15.5"
          fill="none"
          stroke={color}
          strokeWidth={strokeWidth}
          strokeDasharray={`${strokeLen} ${remainder}`}
          strokeLinecap="round"
        />
      </svg>
      <div className="absolute inset-0 flex items-center justify-center">
        <span className="text-[9px] font-bold text-gray-700 pointer-events-none select-none">
          {Math.round(animated)}
        </span>
      </div>
    </div>
  );
}
