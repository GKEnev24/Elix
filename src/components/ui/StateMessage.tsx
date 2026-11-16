import type { ReactNode } from "react";

interface StateMessageProps {
  title: string;
  text?: string;
  tone?: "neutral" | "error";
  children?: ReactNode; // actions
}

// shared block for empty and error states
export function StateMessage({
  title,
  text,
  tone = "neutral",
  children,
}: StateMessageProps) {
  return (
    <div
      role={tone === "error" ? "alert" : undefined}
      className={`rounded-[28px] px-5 py-9 text-center ${
        tone === "error" ? "border border-danger/25 bg-danger-soft" : "glass"
      }`}
    >
      <p className="font-display text-lg font-bold">{title}</p>
      {text && <p className="mt-1 text-sm text-muted">{text}</p>}
      {children && (
        <div className="mt-5 flex flex-wrap justify-center gap-2">
          {children}
        </div>
      )}
    </div>
  );
}

export function Spinner({ label }: { label: string }) {
  return (
    <div
      role="status"
      className="flex flex-col items-center gap-4 py-10 text-center"
    >
      <span
        aria-hidden
        className="animate-elix-pulse bg-logo size-14 rounded-full"
      />
      <p className="text-sm text-muted">{label}</p>
    </div>
  );
}
