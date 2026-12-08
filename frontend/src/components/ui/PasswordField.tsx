import { forwardRef, useState, type InputHTMLAttributes, type ReactNode } from "react";

type Props = InputHTMLAttributes<HTMLInputElement> & { label: string; error?: string; hint?: ReactNode };

/** Password input with a Show / Hide button, which helps a lot on phones. */
export const PasswordField = forwardRef<HTMLInputElement, Props>(function PasswordField(
  { label, error, hint, id, ...rest }, ref) {
  const [show, setShow] = useState(false);
  const fieldId = id ?? rest.name;
  return (
    <div>
      <label htmlFor={fieldId} className="mb-1.5 block text-[13.5px] font-semibold text-muted">{label}</label>
      <div className="relative">
        <input ref={ref} id={fieldId} type={show ? "text" : "password"} aria-invalid={!!error}
          className={`input !pr-[74px] ${error ? "!border-danger" : ""}`} {...rest} />
        <button type="button" onClick={() => setShow((s) => !s)} aria-pressed={show}
          aria-label={show ? "Hide password" : "Show password"}
          className="absolute right-1.5 top-1/2 min-h-[36px] -translate-y-1/2 rounded-lg px-3 text-[13px] font-bold text-primary hover:bg-primary-soft">
          {show ? "Hide" : "Show"}
        </button>
      </div>
      {error ? <span className="mt-1 block text-[13px] text-danger">{error}</span>
        : hint && <span className="mt-1 block text-[13px] text-muted">{hint}</span>}
    </div>
  );
});
