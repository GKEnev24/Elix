import type { ReactNode } from "react";

interface ChipProps {
  children: ReactNode;
  color?: string; // hex, e.g. from EMOTION_COLORS
}

export function Chip({ children, color }: ChipProps) {
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full bg-accent-soft px-3 py-1 text-xs font-medium"
      style={color ? { backgroundColor: `${color}33` } : undefined}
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
