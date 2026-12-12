import { useQuery } from "@tanstack/react-query";
import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { publicApi } from "@/api/admin";
import { formatKes, formatUsd } from "@/api/billing";
import { API_BASE } from "@/api/emailApi";
import { Logo } from "@/components/layout/AuthLayout";
import { DomainHealthCard } from "@/components/marketing/ProductPreview";
import { ButtonLink } from "@/components/ui/Button";
import { Icon, type IconName } from "@/components/ui/Icon";
import { WEBMAIL_URL } from "@/lib/webmail";
import { AddressPlayground, Comparison, Reveal, Security, SetupAnimation } from "./sections";
import { AppWindow, MiniWebmail } from "./Showcase";

// Only what the product does today. Prices are not shown until they are set in the admin console.

const NAV = [
  { href: "#how", label: "How it works" },
  { href: "#features", label: "Features" },
  { href: "#security", label: "Security" },
  { href: "#developers", label: "Developers" },
  { href: "#plans", label: "Plans" },
  { href: "#faq", label: "FAQ" },
];

const APPS = ["Webmail", "iPhone Mail", "Gmail app", "Outlook", "Apple Mail", "Thunderbird"];

const PAY = ["M-Pesa", "Airtel Money", "Visa", "Mastercard"];

const STATS = [
  { value: "4 records", label: "MX, SPF, DKIM and DMARC added for you" },
  { value: "1 minute", label: "to set up a phone from a setup link" },
  { value: "1,000 free", label: "Email API emails a month on the trial, and more on every paid plan" },
  { value: "M-Pesa", label: "Airtel Money, Visa and Mastercard too" },
];

const STEPS = [
  { title: "Add your domain", body: "Type the domain you already own, like yourbusiness.co.ke. Your website keeps working." },
  { title: "Approve the DNS changes", body: "Connect Spaceship and we add every record for you. Other providers get copy-paste steps that we check." },
  { title: "Invite your team", body: "Create mailboxes and send each person a setup link. Their phone is reading mail in about a minute." },
];

// Shown until the server answers; the live limits and (when turned on in admin) prices come from /plans.
const PLANS = [
  { code: "trial", name: "Trial", note: "Try everything for a month", domains: 1, mailboxes: 3, storage: "1 GB", api: 1000, featured: false, cta: "Start free trial" },
  { code: "starter", name: "Starter", note: "For a small shop or office", domains: 5, mailboxes: 5, storage: "5 GB", api: 5000, featured: false, cta: "Choose Starter" },
  { code: "business", name: "Business", note: "For growing teams", domains: 10, mailboxes: 25, storage: "10 GB", api: 20000, featured: true, cta: "Choose Business" },
  { code: "reseller", name: "Reseller", note: "For IT providers and agencies", domains: 100, mailboxes: 150, storage: "10 GB", api: 50000, featured: false, cta: "Choose Reseller" },
];

const INCLUDED = ["DNS setup and repair", "Phone setup links", "Webmail", "Spam filtering", "DKIM signing", "Daily health checks",
  "Email API for your app", "Templates and webhooks", "1,000+ API emails a month"];

export const FAQ = [
  { q: "Do I need to buy a new domain?", a: "No. Use the domain you already have. If your website is on it, it keeps working: we only add the records email needs." },
  { q: "My domain is not on Spaceship. Can I still use KitoMail?", a: "Yes. We show you each record to add at your provider, with copy buttons, and we check them for you until they are right." },
  { q: "Will my emails land in spam?", a: "Every message is signed with DKIM and covered by SPF and DMARC, the checks Gmail and Outlook look for. We watch those records all day and tell you if one breaks." },
  { q: "Can I use my .co.ke domain?", a: "Yes. KitoMail works with any domain you own, wherever you bought it: .co.ke, .ke, .com, .org and the rest. You keep the domain and your website; we only add the records email needs." },
  { q: "How long does setup take?", a: "Adding your domain and creating mailboxes takes a few minutes. New DNS records usually start working within an hour, though a few providers take longer. We check them for you and tell you the moment mail is ready." },
  { q: "Which apps work?", a: "Every mailbox works in the browser at mail.kitomailer.com, with nothing to install. It also works in any app that speaks IMAP and SMTP: the iPhone and Android mail apps, Gmail, Outlook, Apple Mail and Thunderbird. iPhones get a one-tap setup profile." },
  { q: "How do I pay?", a: "With M-Pesa, Airtel Money, Visa or Mastercard. You pay for 1, 3 or 12 months at a time and nothing renews on its own. We remind you three days before your plan ends." },
  { q: "Do you have an email API for sending from my website or app?", a: "Yes. The KitoMail Email API sends order confirmations, receipts, one-time codes and password resets from your own domain with one HTTPS request, signed with DKIM. It has templates, scheduled sending, delivery tracking and webhooks, with examples in cURL, Node.js, Python and PHP at kitomailer.com/docs." },
  { q: "How many emails can I send through the Email API?", a: "Every plan includes Email API emails each month: 1,000 on the free trial and more on paid plans (see Pricing). Each recipient counts once, and the count starts again on the 1st. When they run out you buy more in the dashboard: type a dollar amount and see how many emails it buys: US$1 gets 1,000, paid by card. Bought emails never expire. Your team's mailboxes have their own sending allowance, separate from the API." },
  { q: "What happens after the trial?", a: "The trial needs no card. If you do not choose a plan, sending pauses but mail keeps arriving, so nothing is lost while you decide." },
];

function Container({ children, className = "" }: { children: ReactNode; className?: string }) {
  return <div className={`mx-auto w-full max-w-[1200px] px-5 sm:px-8 ${className}`}>{children}</div>;
}

function Eyebrow({ children, light }: { children: ReactNode; light?: boolean }) {
  return <div className={`text-[13px] font-bold uppercase tracking-[.14em] ${light ? "text-[#A9BCFF]" : "text-primary"}`}>{children}</div>;
}

function Heading({ eyebrow, title, body, center, light }: { eyebrow: string; title: string; body?: string; center?: boolean; light?: boolean }) {
  return (
    <div className={center ? "mx-auto max-w-[780px] text-center" : "max-w-[720px]"}>
      <Eyebrow light={light}>{eyebrow}</Eyebrow>
      <h2 className={`mt-3 text-[32px] font-extrabold leading-[1.1] tracking-[-0.035em] sm:text-[44px] ${light ? "text-white" : "text-text"}`}>{title}</h2>
      {body && <p className={`mt-4 text-[17px] leading-relaxed ${light ? "text-navy-text" : "text-muted"}`}>{body}</p>}
    </div>
  );
}

function Nav() {
  const [open, setOpen] = useState(false);
  return (
    <header className="sticky top-0 z-30 border-b border-white/10 bg-[#0E1A2B]/90 backdrop-blur-md">
      <Container className="flex h-16 items-center justify-between">
        <Logo />
        <nav className="hidden items-center gap-7 lg:flex">
          {NAV.map((n) => (
            <a key={n.href} href={n.href} className="text-[14.5px] font-semibold text-navy-text no-underline transition hover:text-white">{n.label}</a>
          ))}
        </nav>
        <div className="hidden items-center gap-2 lg:flex">
          <Link to="/login" className="rounded-lg px-3 py-2 text-[14.5px] font-bold text-white no-underline hover:bg-white/10">Sign in</Link>
          <ButtonLink to="/register" className="!min-h-[40px]">Start free trial</ButtonLink>
        </div>
        <button className="grid h-10 w-10 place-items-center rounded-lg text-white lg:hidden" aria-label="Menu"
          aria-expanded={open} onClick={() => setOpen(!open)}>
          <Icon name="menu" />
        </button>
      </Container>
      {open && (
        <div className="border-t border-white/10 bg-navy px-5 pb-5 lg:hidden">
          {NAV.map((n) => (
            <a key={n.href} href={n.href} onClick={() => setOpen(false)}
              className="block border-b border-white/10 py-3 text-[15px] font-semibold text-white no-underline">{n.label}</a>
          ))}
          <div className="mt-4 grid grid-cols-2 gap-3">
            <ButtonLink to="/login" variant="secondary">Sign in</ButtonLink>
            <ButtonLink to="/register">Start free trial</ButtonLink>
          </div>
        </div>
      )}
    </header>
  );
}

function Hero() {
  return (
    <section className="relative overflow-hidden bg-navy">
      <div aria-hidden className="pointer-events-none absolute left-1/2 top-[-240px] h-[560px] w-[1000px] -translate-x-1/2 rounded-full bg-primary/40 blur-[120px]" />
      <div aria-hidden className="pointer-events-none absolute bottom-[-200px] right-[-120px] h-[480px] w-[480px] rounded-full bg-[#14B8A6]/20 blur-[120px]" />
      <div aria-hidden className="pointer-events-none absolute bottom-[-160px] left-[-160px] h-[420px] w-[420px] rounded-full bg-[#7C3AED]/20 blur-[120px]" />

      <Container className="relative pt-16 text-center sm:pt-24">
        <a href="#developers" className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[.06] py-1 pl-1 pr-3 text-[13px] font-semibold text-navy-text no-underline transition hover:border-white/30 hover:text-white">
          <span className="rounded-full bg-[#5EEAD4] px-2 py-0.5 text-[11.5px] font-bold text-navy">New</span>
          Email API: 1,000 free emails a month
          <Icon name="arrow" size={14} strokeWidth={2.2} />
        </a>
        <h1 className="mx-auto mt-6 max-w-[900px] text-[42px] font-extrabold leading-[1.04] tracking-[-0.045em] text-white sm:text-[64px] lg:text-[72px]">
          Business email on your own domain, <span className="bg-gradient-to-r from-[#8EA6FF] via-[#7DD3FC] to-[#5EEAD4] bg-clip-text text-transparent">set up for you.</span>
        </h1>
        <p className="mx-auto mt-6 max-w-[620px] text-[17px] leading-relaxed text-navy-text sm:text-[19px]">
          Professional email hosting for businesses in Kenya. Give your team addresses like you@yourbusiness.co.ke:
          we add the DNS records, create the mailboxes and get every phone reading mail. No IT person needed. And
          your app can send receipts and codes through our Email API, with 1,000 free emails a month and more on every paid plan.
        </p>
        <div className="mt-9 flex flex-col justify-center gap-3 sm:flex-row">
          <ButtonLink to="/register" className="!min-h-[52px] !px-7 !text-[15.5px]">
            Start your free trial <Icon name="arrow" size={18} strokeWidth={2.2} />
          </ButtonLink>
          <a href="#how" className="inline-flex min-h-[52px] items-center justify-center rounded-[10px] border border-white/20 bg-white/[.04] px-7 text-[15.5px] font-bold text-white no-underline transition hover:bg-white/10">
            See how it works
          </a>
        </div>
        <p className="mt-5 text-[13.5px] text-navy-muted">1 month free · No card needed · Set up in minutes</p>

        <div className="relative mx-auto mt-14 max-w-[1080px] sm:mt-16">
          <AppWindow />
        </div>
      </Container>
      <div className="h-16 sm:h-24" />
    </section>
  );
}

function Apps() {
  return (
    <section className="border-t border-white/10 bg-navy">
      <Container className="flex flex-col items-center gap-5 py-9 lg:flex-row lg:justify-between">
        <span className="text-[14px] font-semibold text-navy-muted">Works in the apps your team already uses</span>
        <ul className="flex list-none flex-wrap items-center justify-center gap-x-9 gap-y-3 p-0">
          {APPS.map((a) => (
            <li key={a} className="text-[16px] font-extrabold tracking-[-0.01em] text-white/55">{a}</li>
          ))}
        </ul>
      </Container>
    </section>
  );
}

function Stats() {
  return (
    <section className="bg-[#EEF2FF]">
      <Container className="pb-4 pt-16">
        <dl className="m-0 grid grid-cols-2 gap-px overflow-hidden rounded-2xl border border-[#D9E0FB] bg-[#D9E0FB] shadow-[0_20px_50px_-30px_rgba(53,86,232,.45)] lg:grid-cols-4">
          {STATS.map((s) => (
            <div key={s.value} className="bg-white p-5 sm:p-7">
              <dt className="text-[22px] font-extrabold tracking-[-0.03em] text-primary-ink sm:text-[30px]">{s.value}</dt>
              <dd className="m-0 mt-1 text-[13px] leading-snug text-muted sm:text-[14.5px]">{s.label}</dd>
            </div>
          ))}
        </dl>
      </Container>
    </section>
  );
}

function HowItWorks() {
  return (
    <section id="how" className="scroll-mt-16 bg-[#EEF2FF] py-20 md:py-28">
      <Container className="grid items-center gap-14 lg:grid-cols-2">
        <div>
          <Heading eyebrow="How it works" title="From domain to inbox in three steps"
            body="No servers to rent and no settings to look up. Most businesses finish in one sitting." />
          <ol className="mt-10 flex list-none flex-col p-0">
            {STEPS.map((s, i) => (
              <li key={s.title} className="relative flex gap-5 pb-8 last:pb-0">
                {i < STEPS.length - 1 && <span aria-hidden className="absolute left-[19px] top-11 h-[calc(100%-44px)] w-px bg-primary/25" />}
                <span className="grid h-10 w-10 flex-none place-items-center rounded-full bg-primary text-[15px] font-extrabold text-white shadow-[0_8px_20px_-8px_rgba(53,86,232,.8)]">{i + 1}</span>
                <div className="pt-1.5">
                  <h3 className="text-[18px] font-extrabold text-text">{s.title}</h3>
                  <p className="mt-1.5 text-[15.5px] leading-relaxed text-muted">{s.body}</p>
                </div>
              </li>
            ))}
          </ol>
        </div>
        <Reveal><SetupAnimation /></Reveal>
      </Container>
    </section>
  );
}

const TINTS = {
  blue: { icon: "bg-primary-soft text-primary", panel: "bg-gradient-to-br from-[#E8EDFF] to-[#DCE4FF]" },
  teal: { icon: "bg-[#D5F5EC] text-[#0F7A63]", panel: "bg-gradient-to-br from-[#E3F8F2] to-[#CFF1E7]" },
  violet: { icon: "bg-[#EDE5FF] text-[#6B3FC4]", panel: "bg-gradient-to-br from-[#F1EBFF] to-[#E4D9FF]" },
  amber: { icon: "bg-[#FFEDD2] text-[#A15C00]", panel: "bg-gradient-to-br from-[#FFF4E2] to-[#FFE6C2]" },
  rose: { icon: "bg-[#FFE1E7] text-[#B4234A]", panel: "bg-gradient-to-br from-[#FFEDF0] to-[#FFDCE3]" },
};

function Tile({ icon, title, body, children, className = "", tall, tint = "blue" }:
  { icon: IconName; title: string; body: string; children?: ReactNode; className?: string; tall?: boolean; tint?: keyof typeof TINTS }) {
  const t = TINTS[tint];
  return (
    <Reveal className={`flex flex-col overflow-hidden rounded-2xl border border-white bg-white shadow-[0_24px_50px_-35px_rgba(14,26,43,.4)] ${className}`}>
      <div className="flex-1 p-7">
        <span className={`grid h-10 w-10 place-items-center rounded-xl ${t.icon}`}><Icon name={icon} size={20} /></span>
        <h3 className="mt-5 text-[19px] font-extrabold tracking-[-0.01em] text-text">{title}</h3>
        <p className="mt-2 text-[15px] leading-relaxed text-muted">{body}</p>
      </div>
      {children && <div className={`flex flex-none items-center justify-center ${t.panel} p-6 ${tall ? "h-[370px]" : "h-[240px]"}`}>{children}</div>}
    </Reveal>
  );
}

function AlertTimeline() {
  const rows = [
    { t: "08:00", label: "All records correct", ok: true },
    { t: "11:20", label: "SPF changed at your provider", ok: false },
    { t: "11:21", label: "We emailed you the fix", ok: true },
    { t: "11:34", label: "All records correct again", ok: true },
  ];
  return (
    <ol className="w-full max-w-[300px] list-none rounded-xl border border-border bg-white p-4 pl-8 shadow-[0_20px_40px_-24px_rgba(14,26,43,.35)]" aria-hidden="true">
      {rows.map((r) => (
        <li key={r.t} className="relative border-l border-border pb-3 pl-4 last:pb-0">
          <span className={`absolute -left-[5px] top-1 h-2.5 w-2.5 rounded-full ring-4 ring-white ${r.ok ? "bg-ok" : "bg-warn-strong"}`} />
          <div className="font-mono text-[10.5px] text-muted">{r.t}</div>
          <div className="text-[12.5px] font-semibold text-text">{r.label}</div>
        </li>
      ))}
    </ol>
  );
}

function SendMeter() {
  return (
    <div className="w-full max-w-[300px] rounded-xl border border-border bg-white p-4 shadow-[0_20px_40px_-24px_rgba(14,26,43,.35)]" aria-hidden="true">
      <div className="flex items-baseline justify-between">
        <span className="text-[12.5px] font-bold text-text">Sent today</span>
        <span className="text-[12px] text-muted"><b className="text-text">142</b> of 500</span>
      </div>
      <div className="mt-2.5 h-2 overflow-hidden rounded-full bg-neutral-soft"><div className="h-full w-[28%] rounded-full bg-primary" /></div>
      <div className="mt-4 flex items-start gap-2.5 rounded-lg bg-warn-soft p-3 text-[11.5px] leading-snug text-warn">
        <Icon name="pause" size={14} className="mt-0.5 flex-none" />
        A sudden burst pauses only that mailbox, so one stolen password cannot get your domain blocked.
      </div>
    </div>
  );
}

function QrCard() {
  return (
    <div className="flex w-full max-w-[320px] items-center gap-4 rounded-xl border border-border bg-white p-4 shadow-[0_20px_40px_-24px_rgba(14,26,43,.35)]" aria-hidden="true">
      <div className="grid h-[84px] w-[84px] flex-none place-items-center rounded-lg bg-bg text-text"><Icon name="qr" size={56} strokeWidth={1.4} /></div>
      <div className="min-w-0">
        <div className="text-[10.5px] font-semibold uppercase tracking-[.08em] text-muted">Set up your phone</div>
        <div className="truncate text-[12.5px] font-extrabold text-text">brian@wanjikubakery.co.ke</div>
        <div className="mt-2 inline-flex rounded-md bg-primary px-2.5 py-1 text-[11px] font-bold text-white">Install on iPhone</div>
      </div>
    </div>
  );
}

function Features() {
  return (
    <section id="features" className="scroll-mt-16 bg-gradient-to-b from-[#E6FAF4] to-[#EEF2FF] py-20 md:py-28">
      <Container>
        <Heading eyebrow="Features" title="Everything email needs, nothing to maintain"
          body="KitoMail runs the mail servers, keeps your records correct and looks after deliverability, so your team just reads and sends mail." />
        <div className="mt-14 grid gap-5 lg:grid-cols-6">
          <Tile tall className="lg:col-span-3" icon="globe" title="DNS done for you"
            body="Connect your Spaceship account once. We work out exactly which records your domain needs, show you every change and add them when you approve.">
            <DomainHealthCard className="w-full max-w-[340px] !border-border !shadow-[0_20px_40px_-24px_rgba(14,26,43,.35)]" />
          </Tile>
          <Tile tall tint="teal" className="lg:col-span-3" icon="mail" title="Webmail in any browser"
            body="Every mailbox opens at mail.kitomailer.com with nothing to install. Read, search and send from any computer, in your own brand colours.">
            <MiniWebmail />
          </Tile>
          <Tile tint="violet" className="lg:col-span-2" icon="phone" title="Phones ready in a minute"
            body="Each person gets a private link with a QR code, a one-tap iPhone profile and clear steps for Android.">
            <QrCard />
          </Tile>
          <Tile tint="amber" className="lg:col-span-2" icon="pulse" title="Watched all day"
            body="Records break by accident, often when a website moves. We spot it and tell you how to fix it.">
            <AlertTimeline />
          </Tile>
          <Tile tint="rose" className="lg:col-span-2" icon="shield" title="Sending limits that protect you"
            body="Each mailbox has a daily limit, and unusual bursts pause only that mailbox until you resume it.">
            <SendMeter />
          </Tile>
        </div>
      </Container>
    </section>
  );
}

const SNIPPET = `curl https://api.kitomailer.com/v1/emails \\
  -H "Authorization: Bearer $KITOMAIL_API_KEY" \\
  -H "Content-Type: application/json" \\
  -d '{
    "from": "Acme Orders <orders@acme.co.ke>",
    "to": "jane@example.com",
    "subject": "Your order #1042 is confirmed",
    "html": "<p>Thank you, Jane!</p>"
  }'`;

const DEV_POINTS = [
  { icon: "mail", text: "Send from your own verified domain, signed with its DKIM key" },
  { icon: "pulse", text: "Delivered, bounced and spam reports per recipient, by API or webhook" },
  { icon: "lock", text: "Keys locked to your server's IP addresses" },
  { icon: "check", text: "Templates with {{ placeholders }}, and sending scheduled up to 72 hours ahead" },
] as const;

function Developers() {
  return (
    <section id="developers" className="scroll-mt-16 bg-white py-20 md:py-28">
      <Container className="grid items-center gap-12 lg:grid-cols-[1fr_1.1fr]">
        <div>
          <Heading eyebrow="Email API for developers" title="A transactional email API on your own domain"
            body="Order confirmations, receipts, one-time codes and password resets, sent with one HTTPS request from the same domain your team uses. Every plan includes emails each month, 1,000 on the free trial, and more cost US$1 per 1,000. Templates, scheduling and delivery webhooks included." />
          <ul className="mt-7 flex list-none flex-col gap-3.5 p-0">
            {DEV_POINTS.map((d) => (
              <li key={d.text} className="flex items-start gap-3 text-[15.5px] text-text">
                <span className="grid h-8 w-8 flex-none place-items-center rounded-lg bg-primary-soft text-primary-ink">
                  <Icon name={d.icon} size={17} strokeWidth={2} />
                </span>
                <span className="pt-1">{d.text}</span>
              </li>
            ))}
          </ul>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row">
            <ButtonLink to="/docs">Read the API docs <Icon name="arrow" size={18} strokeWidth={2.2} /></ButtonLink>
            <ButtonLink to="/register" variant="secondary">Get an API key</ButtonLink>
          </div>
        </div>
        <div className="min-w-0 overflow-hidden rounded-2xl border border-[#1E2B4A] bg-[#0B1424] shadow-[0_40px_80px_-40px_rgba(14,26,43,.7)]">
          <div className="flex items-center gap-2 border-b border-white/10 px-4 py-3">
            <span className="h-3 w-3 rounded-full bg-[#FF5F57]" /><span className="h-3 w-3 rounded-full bg-[#FEBC2E]" /><span className="h-3 w-3 rounded-full bg-[#28C840]" />
            <span className="ml-3 text-[12.5px] font-semibold text-navy-muted">POST /v1/emails</span>
          </div>
          <pre className="m-0 overflow-x-auto p-5 text-[13px] leading-[1.7] text-[#DCE3F5]"><code className="font-mono">{SNIPPET}</code></pre>
          <div className="flex flex-wrap items-center gap-x-3 gap-y-1 border-t border-white/10 px-5 py-3.5 font-mono text-[12.5px]">
            <span className="rounded-md bg-[#14532D] px-2 py-0.5 font-bold text-[#86EFAC]">202 Accepted</span>
            <span className="text-navy-text">{'{ "id": "0193b2a4-…", "status": "queued" }'}</span>
          </div>
          <div className="flex flex-wrap gap-2 border-t border-white/10 px-5 py-3.5">
            {["cURL", "Node.js", "Python", "PHP"].map((l) => (
              <span key={l} className="rounded-full bg-white/[.07] px-2.5 py-1 text-[12px] font-semibold text-navy-text">{l}</span>
            ))}
            <span className="ml-auto text-[12px] font-semibold text-navy-muted">Examples in the docs</span>
          </div>
        </div>
      </Container>
    </section>
  );
}

function usePlans() {
  const live = useQuery({ queryKey: ["public-plans"], queryFn: publicApi.plans, staleTime: 5 * 60_000, retry: false }).data;
  return PLANS.flatMap((p) => {
    const l = live?.plans.find((x) => x.code === p.code);
    if (live && !l) return [];   // no longer sold
    return [{
      ...p,
      domains: l?.max_domains ?? p.domains,
      mailboxes: l?.max_mailboxes ?? p.mailboxes,
      storage: l ? `${Math.round(l.storage_mb_per_mailbox / 1024)} GB` : p.storage,
      api: l?.api_emails_per_month ?? p.api,
      price: l?.price_kes_cents ?? null,
      usd: l?.price_usd_cents ?? null,
    }];
  });
}

function Plans() {
  const plans = usePlans();
  return (
    <section id="plans" className="relative scroll-mt-16 overflow-hidden bg-gradient-to-b from-navy to-[#16245A] py-20 md:py-28">
      <div aria-hidden className="pointer-events-none absolute left-1/2 top-1/3 h-[420px] w-[900px] -translate-x-1/2 rounded-full bg-primary/30 blur-[120px]" />
      <Container>
        <Heading light center eyebrow="Plans" title="Start free, grow when you need to"
          body="Business email plans for a single shop up to an agency managing many domains. Pay for 1, 3 or 12 months at a time. Nothing renews without you." />
        <div className="relative mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {plans.map((p) => (
            <div key={p.name} className={`relative flex flex-col rounded-2xl border p-7 ${p.featured ? "border-white bg-white shadow-[0_40px_80px_-30px_rgba(53,86,232,.9)]" : "border-white/10 bg-white/[.05] text-white backdrop-blur"}`}>
              <div className="flex items-center justify-between">
                <div className={`text-[20px] font-extrabold ${p.featured ? "text-text" : "text-white"}`}>{p.name}</div>
                {p.featured && <span className="rounded-full bg-primary-soft px-2.5 py-1 text-[11.5px] font-bold text-primary-ink">Most popular</span>}
              </div>
              <div className={`mt-1 text-[14px] ${p.featured ? "text-muted" : "text-navy-text"}`}>{p.note}</div>
              {p.price !== null && (
                <div className={`mt-5 flex items-baseline gap-1.5 ${p.featured ? "text-text" : "text-white"}`}>
                  {p.code === "trial" ? <span className="text-[30px] font-extrabold tracking-[-0.03em]">Free</span> : <>
                    <span className="text-[30px] font-extrabold tracking-[-0.03em]">{p.usd ? formatUsd(p.usd) : formatKes(p.price)}</span>
                    <span className={`text-[14px] ${p.featured ? "text-muted" : "text-navy-text"}`}>/ month</span>
                  </>}
                </div>
              )}
              {p.price !== null && (p.code === "trial" || !!p.usd) && (
                <div className={`text-[13px] ${p.featured ? "text-muted" : "text-navy-text"}`}>{p.code === "trial" ? "For your first month, no card needed" : `About ${formatKes(p.price)}, by M-Pesa, Airtel Money or card`}</div>
              )}
              <div className={`mt-6 border-t pt-6 ${p.featured ? "border-border" : "border-white/10"}`}>
                <ul className={`flex list-none flex-col gap-3 p-0 text-[14.5px] ${p.featured ? "text-text" : "text-white"}`}>
                  {[`${p.domains} ${p.domains === 1 ? "domain" : "domains"}`, `${p.mailboxes} mailboxes`, `${p.storage} per mailbox`,
                    ...(p.api > 0 ? [`${p.api.toLocaleString("en-US")} API emails a month`] : [])].map((l) => (
                    <li key={l} className="flex items-center gap-2.5">
                      <Icon name="check" size={16} strokeWidth={2.4} className={p.featured ? "text-primary" : "text-[#5EEAD4]"} /> {l}
                    </li>
                  ))}
                </ul>
              </div>
              <ButtonLink to="/register" variant={p.featured ? "primary" : "secondary"} className={`mt-8 w-full ${p.featured ? "" : "!border-white/20 !bg-white/10 !text-white hover:!bg-white/20"}`}>{p.cta}</ButtonLink>
            </div>
          ))}
        </div>

        <div className="relative mt-8 flex flex-col gap-6 rounded-2xl border border-white/10 bg-white/[.05] p-7 lg:flex-row lg:items-center lg:justify-between">
          <div>
            <div className="text-[15px] font-extrabold text-white">Every plan includes</div>
            <ul className="mt-3 grid list-none grid-cols-1 gap-x-8 gap-y-2 p-0 text-[14px] text-navy-text sm:grid-cols-3">
              {INCLUDED.map((i) => (
                <li key={i} className="flex items-center gap-1.5"><Icon name="check" size={14} strokeWidth={2.6} className="text-[#5EEAD4]" />{i}</li>
              ))}
            </ul>
          </div>
          <div className="flex-none">
            <div className="text-[12.5px] font-semibold text-navy-muted lg:text-right">Pay with</div>
            <ul className="mt-2 flex list-none flex-wrap gap-2 p-0">
              {PAY.map((m) => (
                <li key={m} className="rounded-lg bg-white px-3 py-1.5 text-[13px] font-bold text-text">{m}</li>
              ))}
            </ul>
          </div>
        </div>
      </Container>
    </section>
  );
}

function Faq() {
  return (
    <section id="faq" className="scroll-mt-16 bg-[#F3F0FF] py-20 md:py-28">
      <Container className="grid gap-12 lg:grid-cols-[1fr_1.6fr]">
        <div>
          <Heading eyebrow="FAQ" title="Questions, answered" />
          <p className="mt-4 text-[16px] leading-relaxed text-muted">
            Still unsure? Start the free trial and add your domain. You can look at every DNS change before anything is applied.
          </p>
        </div>
        <div className="flex flex-col gap-3">
          {FAQ.map((f) => (
            <details key={f.q} className="group rounded-2xl bg-white px-6 py-5 shadow-[0_12px_30px_-24px_rgba(76,29,149,.5)]">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-6 text-[16.5px] font-bold text-text [&::-webkit-details-marker]:hidden">
                {f.q}
                <span className="grid h-8 w-8 flex-none place-items-center rounded-full bg-[#F3F0FF] text-[#6B3FC4] transition group-open:rotate-45 group-open:bg-primary group-open:text-white">
                  <Icon name="plus" size={15} strokeWidth={2.2} />
                </span>
              </summary>
              <p className="mt-3 max-w-[640px] pr-12 text-[15.5px] leading-relaxed text-muted">{f.a}</p>
            </details>
          ))}
        </div>
      </Container>
    </section>
  );
}

function FinalCta() {
  return (
    <section className="bg-[#F3F0FF] pb-20 md:pb-28">
      <Container>
        <div className="relative overflow-hidden rounded-3xl bg-gradient-to-br from-primary via-[#3B4FD8] to-[#6B3FC4] px-8 py-16 text-center md:py-20">
          <div aria-hidden className="pointer-events-none absolute left-1/2 top-0 h-[300px] w-[700px] -translate-x-1/2 -translate-y-1/2 rounded-full bg-[#5EEAD4]/30 blur-3xl" />
          <h2 className="relative mx-auto max-w-[720px] text-[32px] font-extrabold leading-[1.1] tracking-[-0.035em] text-white sm:text-[46px]">
            Give your business the email address it deserves.
          </h2>
          <p className="relative mx-auto mt-5 max-w-[520px] text-[17px] text-white/80">Try KitoMail free for a month. No card, no IT person, no long setup.</p>
          <div className="relative mt-9 flex flex-col justify-center gap-3 sm:flex-row">
            <Link to="/register" className="inline-flex min-h-[52px] items-center justify-center gap-2 rounded-[10px] bg-white px-7 text-[15.5px] font-bold text-text no-underline hover:bg-white/90">
              Start your free trial <Icon name="arrow" size={18} strokeWidth={2.2} />
            </Link>
            <Link to="/login" className="inline-flex min-h-[52px] items-center justify-center rounded-[10px] border border-white/25 px-7 text-[15.5px] font-bold text-white no-underline hover:bg-white/10">
              Sign in
            </Link>
          </div>
        </div>
      </Container>
    </section>
  );
}

function Footer() {
  const cols: { title: string; links: { label: string; href?: string; to?: string; ext?: boolean }[] }[] = [
    { title: "Product", links: NAV.filter((n) => n.href !== "#developers").slice(0, 4).map((n) => ({ label: n.label, href: n.href })) },
    { title: "Developers", links: [{ label: "Email API docs", to: "/docs" }, { label: "Quick start", to: "/docs#quick-start" }, { label: "Webhooks", to: "/docs#webhooks" }, { label: "OpenAPI spec", href: `${API_BASE}/openapi.json`, ext: true }] },
    { title: "Get started", links: [{ label: "Start free trial", to: "/register" }, { label: "Sign in", to: "/login" }, { label: "Open webmail", href: WEBMAIL_URL, ext: true }] },
  ];
  return (
    <footer className="bg-navy">
      <Container className="grid gap-10 py-14 sm:grid-cols-3 md:grid-cols-[1.6fr_1fr_1fr_1fr] [&>:first-child]:sm:col-span-3 [&>:first-child]:md:col-span-1">
        <div>
          <Logo />
          <p className="mt-4 max-w-[340px] text-[14.5px] leading-relaxed text-navy-text">
            Business email hosting in Kenya, on your own domain, with the DNS, phones and deliverability looked after for you.
          </p>
        </div>
        {cols.map((c) => (
          <div key={c.title}>
            <div className="text-[13px] font-bold uppercase tracking-[.1em] text-white">{c.title}</div>
            <ul className="mt-4 flex list-none flex-col gap-2.5 p-0">
              {c.links.map((l) => (
                <li key={l.label}>
                  {l.to
                    ? <Link to={l.to} className="text-[14.5px] text-navy-text no-underline hover:text-white">{l.label}</Link>
                    : <a href={l.href} {...(l.ext ? { target: "_blank", rel: "noreferrer" } : {})} className="text-[14.5px] text-navy-text no-underline hover:text-white">{l.label}</a>}
                </li>
              ))}
            </ul>
          </div>
        ))}
      </Container>
      <div className="border-t border-white/10">
        <Container className="flex flex-col gap-2 py-6 text-[13px] text-navy-muted sm:flex-row sm:justify-between">
          <span>© {new Date().getFullYear()} Blackie Networks. All rights reserved.</span>
          <span>Built in Kenya</span>
        </Container>
      </div>
    </footer>
  );
}

export function LandingPage() {
  return (
    <div className="min-h-screen bg-navy">
      <Nav />
      <main>
        <Hero />
        <Apps />
        <Stats />
        <HowItWorks />
        <Features />
        <AddressPlayground />
        <Security />
        <Comparison />
        <Developers />
        <Plans />
        <Faq />
        <FinalCta />
      </main>
      <Footer />
    </div>
  );
}
