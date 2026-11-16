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
      className={`rounded-3xl border px-5 py-8 text-center ${
        tone === "error"
          ? "border-danger/30 bg-danger-soft"
          : "border-dashed border-line"
      }`}
    >
      <p className="font-medium">{title}</p>
      {text && <p className="mt-1 text-sm text-muted">{text}</p>}
      {children && (
        <div className="mt-4 flex flex-wrap justify-center gap-2">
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
        className="animate-elix-pulse size-12 rounded-full bg-accent/60"
      />
      <p className="text-sm text-muted">{label}</p>
    </div>
  );
}
