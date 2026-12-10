import type { AnchorHTMLAttributes, ButtonHTMLAttributes } from "react";
import { Link, type LinkProps } from "react-router-dom";

type Variant = "primary" | "secondary" | "danger" | "danger-outline" | "ghost" | "soft";

export const BUTTON_STYLES: Record<Variant, string> = {
  primary: "bg-primary text-white hover:brightness-110",
  secondary: "border border-border-strong bg-surface text-text hover:bg-bg",
  danger: "bg-danger text-white hover:brightness-110",
  "danger-outline": "border border-danger-border bg-surface text-danger hover:bg-danger-soft",
  ghost: "text-primary hover:underline px-0",
  soft: "bg-primary-soft text-primary-ink hover:brightness-95",
};

const BASE = "inline-flex min-h-[44px] items-center justify-center gap-2 rounded-[10px] px-[18px] text-[14.5px] font-bold " +
  "transition disabled:cursor-not-allowed disabled:opacity-50";

export function Button({ variant = "primary", loading, className = "", children, disabled, ...rest }:
  ButtonHTMLAttributes<HTMLButtonElement> & { variant?: Variant; loading?: boolean }) {
  return (
    <button {...rest} disabled={disabled || loading} className={`${BASE} ${BUTTON_STYLES[variant]} ${className}`}>
      {loading && <span className="h-3.5 w-3.5 animate-spin rounded-full border-2 border-current border-t-transparent" />}
      {children}
    </button>
  );
}

export function ButtonLink({ variant = "primary", className = "", ...rest }: LinkProps & { variant?: Variant }) {
  return <Link {...rest} className={`${BASE} no-underline ${BUTTON_STYLES[variant]} ${className}`} />;
}

/** A link to another site, styled as a button; opens in a new tab. */
export function ButtonAnchor({ variant = "primary", className = "", ...rest }:
  AnchorHTMLAttributes<HTMLAnchorElement> & { variant?: Variant }) {
  return <a target="_blank" rel="noreferrer" {...rest} className={`${BASE} no-underline ${BUTTON_STYLES[variant]} ${className}`} />;
}
