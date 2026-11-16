import type { ReactNode } from "react";

// soft tints for chips without their own colour, picked by position
const TONES = [
  "bg-[#eeeaff] text-[#3a3690]",
  "bg-[#e0eeff] text-[#234e8c]",
  "bg-[#e4f8ef] text-[#1f5f4e]",
];

interface ChipProps {
  children: ReactNode;
  color?: string; // hex, e.g. from EMOTION_COLORS
  tone?: number;
  size?: "sm" | "md";
}

export function Chip({ children, color, tone = 0, size = "sm" }: ChipProps) {
  return (
    <span
      className={`inline-flex items-center gap-1.5 rounded-full font-medium ${
        size === "md" ? "px-4 py-2 text-sm" : "px-3 py-1 text-xs"
      } ${color ? "text-foreground" : TONES[tone % TONES.length]}`}
      style={
        color
          ? { backgroundColor: `color-mix(in srgb, ${color} 30%, white)` }
          : undefined
      }
    >
      {color && (
        <span
          aria-hidden
          className="size-2 rounded-full"
          style={{ backgroundColor: color }}
        />
      )}
      {children}
    </span>
  );
}
