import { forwardRef, type InputHTMLAttributes, type ReactNode } from "react";

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string; hint?: ReactNode; mono?: boolean };

export const Field = forwardRef<HTMLInputElement, Props>(function Field(
  { label, error, hint, mono, id, className = "", ...rest }, ref) {
  const fieldId = id ?? rest.name;
  return (
    <label htmlFor={fieldId} className="block">
      <span className="mb-1.5 block text-[13.5px] font-semibold text-muted">{label}</span>
      <input ref={ref} id={fieldId} aria-invalid={!!error}
        className={`input ${error ? "!border-danger" : ""} ${mono ? "font-mono text-[14px]" : ""} ${className}`} {...rest} />
      {error ? <span className="mt-1 block text-[13px] text-danger">{error}</span>
        : hint && <span className="mt-1 block text-[13px] text-muted">{hint}</span>}
    </label>
  );
});

export function Select({ label, hideLabel, children, ...rest }:
  React.SelectHTMLAttributes<HTMLSelectElement> & { label: string; hideLabel?: boolean }) {
  return (
    <label className="block">
      <span className={hideLabel ? "sr-only" : "mb-1.5 block text-[13.5px] font-semibold text-muted"}>{label}</span>
      <select {...rest} className="input font-semibold">{children}</select>
    </label>
  );
}
