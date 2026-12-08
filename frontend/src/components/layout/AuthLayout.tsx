import type { ReactNode } from "react";
import { Icon, type IconName } from "@/components/ui/Icon";

// Only what the product does today. Billing and other later features are not advertised here.
const POINTS: { icon: IconName; title: string; body: string }[] = [
  { icon: "globe", title: "DNS done for you", body: "Connect Spaceship and we add MX, SPF, DKIM and DMARC. You review every change first." },
  { icon: "mail", title: "Phones set up in a minute", body: "Each mailbox gets a setup link, a QR code and a one-tap iPhone profile." },
  { icon: "check", title: "Health checked all day", body: "We keep checking your records and tell you the moment one goes wrong." },
];

function Logo() {
  return (
    <div className="flex items-center gap-3">
      <div className="grid h-10 w-10 place-items-center rounded-[11px] bg-primary text-white">
        <Icon name="mail" size={22} strokeWidth={1.8} />
      </div>
      <div>
        <div className="text-[19px] font-extrabold leading-tight text-white">KitoMail</div>
        <div className="text-[12.5px] text-navy-muted">by Blackie Networks</div>
      </div>
    </div>
  );
}

export function AuthLayout({ title, subtitle, children, footer }:
  { title: string; subtitle?: ReactNode; children: ReactNode; footer?: ReactNode }) {
  return (
    <div className="flex min-h-screen flex-col bg-bg lg:flex-row">
      {/* Brand panel: full height on desktop, a short band on phones */}
      <aside className="relative flex flex-col justify-between overflow-hidden bg-navy px-6 py-6 lg:w-[46%] lg:max-w-[640px] lg:px-14 lg:py-12">
        <div aria-hidden className="pointer-events-none absolute -right-40 -top-40 h-[420px] w-[420px] rounded-full bg-primary/25 blur-3xl" />
        <Logo />
        <div className="relative hidden max-w-[460px] lg:block">
          <h2 className="m-0 text-[40px] font-extrabold leading-[1.1] tracking-[-0.03em] text-white">
            Business email on your own domain.
          </h2>
          <p className="mt-4 text-[16px] leading-relaxed text-navy-text">
            Add your domain, create mailboxes for your team, and have everyone reading mail on their phone the same day.
          </p>
          <ul className="mt-10 flex list-none flex-col gap-6 p-0">
            {POINTS.map((p) => (
              <li key={p.title} className="flex gap-4">
                <span className="grid h-11 w-11 flex-none place-items-center rounded-xl bg-white/[.08] text-[#A9BCFF]">
                  <Icon name={p.icon} size={21} />
                </span>
                <div>
                  <div className="text-[15.5px] font-bold text-white">{p.title}</div>
                  <div className="text-[14.5px] text-navy-text">{p.body}</div>
                </div>
              </li>
            ))}
          </ul>
        </div>
        <div className="relative hidden text-[13px] text-navy-muted lg:block">Hosted in Kenya by Blackie Networks.</div>
      </aside>

      {/* Form */}
      <main className="flex flex-1 items-start justify-center px-4 py-8 sm:items-center sm:py-12">
        <div className="w-full max-w-[460px]">
          <h1 className="m-0 text-[30px] font-extrabold tracking-[-0.025em]">{title}</h1>
          {subtitle && <p className="mt-1.5 text-[15px] text-muted">{subtitle}</p>}
          <div className="mt-7">{children}</div>
          {footer && <div className="mt-6 border-t border-border pt-5 text-[14.5px] text-muted">{footer}</div>}
        </div>
      </main>
    </div>
  );
}
