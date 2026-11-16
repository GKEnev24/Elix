import type { ButtonHTMLAttributes } from "react";

export type ButtonVariant = "primary" | "secondary" | "ghost" | "danger" | "mint";

const base =
  "inline-flex min-h-12 items-center justify-center gap-2 rounded-full px-6 text-[15px] font-semibold transition disabled:cursor-not-allowed disabled:opacity-50";

const variants: Record<ButtonVariant, string> = {
  primary:
    "bg-primary-gradient text-white shadow-[0_10px_22px_rgb(91_85_214/0.28)] hover:brightness-110",
  secondary:
    "border border-line bg-surface text-foreground hover:border-accent hover:text-accent-strong",
  ghost: "text-muted hover:bg-accent-soft hover:text-accent-strong",
  danger: "bg-danger text-white hover:brightness-110",
  mint: "bg-mint text-[#1f5f4e] hover:brightness-95",
};

// also used to style links as buttons
export function buttonClass(variant: ButtonVariant = "primary", extra = "") {
  return `${base} ${variants[variant]} ${extra}`;
}

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
}

export function Button({
  variant = "primary",
  className = "",
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button type={type} className={buttonClass(variant, className)} {...props} />
  );
}
