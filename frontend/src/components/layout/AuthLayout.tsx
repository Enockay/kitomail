import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { ProductPreview } from "@/components/marketing/ProductPreview";
import { Icon } from "@/components/ui/Icon";

export function Logo({ dark = true }: { dark?: boolean }) {
  return (
    <Link to="/" className="flex items-center gap-3 no-underline">
      <div className="grid h-10 w-10 place-items-center rounded-[11px] bg-primary text-white">
        <Icon name="mail" size={22} strokeWidth={1.8} />
      </div>
      <div>
        <div className={`text-[19px] font-extrabold leading-tight ${dark ? "text-white" : "text-text"}`}>KitoMail</div>
        <div className={`text-[12.5px] ${dark ? "text-navy-muted" : "text-muted"}`}>by Blackie Networks</div>
      </div>
    </Link>
  );
}

const TRUST = ["1 month free trial", "No card needed", "Built in Kenya"];

export function AuthLayout({ title, subtitle, children, footer }:
  { title: string; subtitle?: ReactNode; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="grid min-h-screen grid-rows-[auto_1fr] bg-bg lg:grid-cols-2 lg:grid-rows-1">
      {/* Brand panel: half the screen on desktop, a short band on phones */}
      <aside className="relative flex flex-col overflow-hidden bg-navy px-6 py-6 lg:sticky lg:top-0 lg:h-screen lg:px-14 lg:py-10">
        <div aria-hidden className="pointer-events-none absolute -right-32 -top-32 h-[460px] w-[460px] rounded-full bg-primary/30 blur-3xl" />
        <div aria-hidden className="pointer-events-none absolute -bottom-40 -left-24 h-[380px] w-[380px] rounded-full bg-[#14B8A6]/15 blur-3xl" />
        <div aria-hidden className="pointer-events-none absolute inset-0 opacity-[.07]"
          style={{ backgroundImage: "radial-gradient(#fff 1px, transparent 1px)", backgroundSize: "22px 22px" }} />
        <div className="relative"><Logo /></div>

        <div className="relative hidden flex-1 flex-col justify-center lg:flex">
          <h2 className="m-0 max-w-[460px] text-[34px] font-extrabold leading-[1.12] tracking-[-0.03em] text-white">
            Your business email, <span className="text-[#A9BCFF]">working by lunchtime.</span>
          </h2>
          <p className="mt-3 max-w-[440px] text-[15.5px] leading-relaxed text-navy-text">
            We set up your domain's records, create the mailboxes and get every phone reading mail.
          </p>
          <ProductPreview className="mt-8 !h-[400px] scale-[.92] origin-top-left xl:scale-100" />
        </div>

        <ul className="relative hidden list-none flex-wrap gap-x-6 gap-y-2 p-0 text-[13px] text-navy-text lg:flex">
          {TRUST.map((t) => (
            <li key={t} className="flex items-center gap-1.5">
              <Icon name="check" size={14} strokeWidth={2.4} className="text-[#5EEAD4]" /> {t}
            </li>
          ))}
        </ul>
      </aside>

      {/* Form */}
      <main className="flex items-start justify-center px-4 py-8 sm:items-center sm:px-8 sm:py-12">
        <div className="w-full max-w-[440px]">
          <h1 className="m-0 text-[30px] font-extrabold tracking-[-0.025em]">{title}</h1>
          {subtitle && <p className="mt-1.5 text-[15px] text-muted">{subtitle}</p>}
          <div className="mt-7">{children}</div>
          {footer && <div className="mt-6 border-t border-border pt-5 text-[14.5px] text-muted">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
