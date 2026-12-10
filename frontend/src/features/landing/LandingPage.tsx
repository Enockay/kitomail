import { useState } from "react";
import { Link } from "react-router-dom";
import { Logo } from "@/components/layout/AuthLayout";
import { DEMO_DOMAIN, DomainHealthCard, PhoneInbox, ProductPreview } from "@/components/marketing/ProductPreview";
import { ButtonLink } from "@/components/ui/Button";
import { Icon, type IconName } from "@/components/ui/Icon";
import { AddressPlayground, AddressStrip, Comparison, Reveal, Security, SetupAnimation } from "./sections";

// Only what the product does today. Prices are not shown until they are set in the admin console.

const NAV = [
  { href: "#how", label: "How it works" },
  { href: "#features", label: "Features" },
  { href: "#plans", label: "Plans" },
  { href: "#faq", label: "Questions" },
];

const APPS = ["KitoMail webmail", "iPhone Mail", "Android Gmail app", "Outlook", "Apple Mail", "Thunderbird", "Any IMAP app"];

const STEPS: { icon: IconName; title: string; body: string }[] = [
  { icon: "globe", title: "Add your domain", body: "Type the domain you already own, like yourbusiness.co.ke. Nothing to install." },
  { icon: "shield", title: "We set up the records", body: "Connect Spaceship and we add MX, SPF, DKIM and DMARC for you. Other providers get copy-paste steps." },
  { icon: "phone", title: "Your team reads mail", body: "Create mailboxes and send each person a setup link. Phones are ready in about a minute." },
];

const PLANS = [
  { name: "Trial", note: "7 days, free", domains: 1, mailboxes: 3, storage: "1 GB", featured: false },
  { name: "Starter", note: "For a small shop", domains: 1, mailboxes: 5, storage: "5 GB", featured: false },
  { name: "Business", note: "For growing teams", domains: 5, mailboxes: 25, storage: "10 GB", featured: true },
  { name: "Reseller", note: "For IT providers", domains: 25, mailboxes: 150, storage: "10 GB", featured: false },
];

const FAQ = [
  { q: "Do I need to buy a new domain?", a: "No. Use the domain you already have. If your website is on it, it keeps working: we only add the records email needs." },
  { q: "My domain is not on Spaceship. Can I still use KitoMail?", a: "Yes. We show you each record to add at your provider, with copy buttons, and we check them for you until they are right." },
  { q: "Will my emails land in spam?", a: "Every message is signed with DKIM and covered by SPF and DMARC, the checks Gmail and Outlook look for. We watch those records all day and tell you if one breaks." },
  { q: "Which apps work?", a: "Every mailbox works in the browser at mail.kitomailer.com, with nothing to install. It also works in any app that speaks IMAP and SMTP: the iPhone and Android mail apps, Gmail, Outlook, Apple Mail and Thunderbird. iPhones get a one-tap setup profile." },
  { q: "What happens after the trial?", a: "You choose the plan that fits your team to keep going. The trial needs no card, so nothing is charged without you choosing a plan." },
];

function Nav() {
  const [open, setOpen] = useState(false);
  return (
    <header className="sticky top-0 z-30 border-b border-border/70 bg-white/85 backdrop-blur">
      <div className="mx-auto flex h-[70px] max-w-[1180px] items-center justify-between px-5">
        <Logo dark={false} />
        <nav className="hidden items-center gap-8 md:flex">
          {NAV.map((n) => (
            <a key={n.href} href={n.href} className="text-[14.5px] font-semibold text-muted no-underline hover:text-text">{n.label}</a>
          ))}
        </nav>
        <div className="hidden items-center gap-3 md:flex">
          <Link to="/login" className="text-[14.5px] font-bold text-text no-underline hover:text-primary">Sign in</Link>
          <ButtonLink to="/register">Start free trial</ButtonLink>
        </div>
        <button className="grid h-10 w-10 place-items-center rounded-lg text-text md:hidden" aria-label="Menu"
          aria-expanded={open} onClick={() => setOpen(!open)}>
          <Icon name="menu" />
        </button>
      </div>
      {open && (
        <div className="border-t border-border bg-white px-5 pb-5 md:hidden">
          {NAV.map((n) => (
            <a key={n.href} href={n.href} onClick={() => setOpen(false)}
              className="block border-b border-border py-3 text-[15px] font-semibold text-text no-underline">{n.label}</a>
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
      <div aria-hidden className="pointer-events-none absolute -right-40 -top-40 h-[560px] w-[560px] rounded-full bg-primary/35 blur-3xl" />
      <div aria-hidden className="pointer-events-none absolute -bottom-48 left-[-10%] h-[420px] w-[420px] rounded-full bg-[#14B8A6]/15 blur-3xl" />
      <div aria-hidden className="pointer-events-none absolute inset-0 opacity-[.07]"
        style={{ backgroundImage: "radial-gradient(#fff 1px, transparent 1px)", backgroundSize: "22px 22px" }} />
      <div className="relative mx-auto grid max-w-[1180px] items-center gap-12 px-5 py-16 md:py-24 lg:grid-cols-[1.05fr_1fr]">
        <div>
          <span className="inline-flex items-center gap-2 rounded-full border border-white/15 bg-white/[.06] px-3 py-1.5 text-[12.5px] font-semibold text-[#C9D4FF]">
            <span className="h-1.5 w-1.5 rounded-full bg-[#5EEAD4]" /> Business email for East African teams
          </span>
          <h1 className="mt-5 text-[40px] font-extrabold leading-[1.05] tracking-[-0.035em] text-white sm:text-[52px]">
            Email on your own domain,{" "}<br className="hidden sm:block" /><span className="bg-gradient-to-r from-[#A9BCFF] to-[#5EEAD4] bg-clip-text text-transparent">set up for you.</span>
          </h1>
          <p className="mt-5 max-w-[540px] text-[17px] leading-relaxed text-navy-text">
            Look professional with you@yourbusiness.co.ke. We handle the DNS records, create the mailboxes and get
            every phone reading mail, without an IT person.
          </p>
          <div className="mt-8 flex flex-wrap gap-3">
            <ButtonLink to="/register" className="!min-h-[52px] !px-6 !text-[15.5px]">
              Start your free trial <Icon name="arrow" size={18} strokeWidth={2.2} />
            </ButtonLink>
            <a href="#how" className="inline-flex min-h-[52px] items-center rounded-[10px] border border-white/20 px-6 text-[15.5px] font-bold text-white no-underline hover:bg-white/[.06]">
              See how it works
            </a>
          </div>
          <ul className="mt-7 flex list-none flex-wrap gap-x-6 gap-y-2 p-0 text-[13.5px] text-navy-text">
            {["7 days free", "No card needed", "Set up in minutes"].map((t) => (
              <li key={t} className="flex items-center gap-1.5"><Icon name="check" size={15} strokeWidth={2.4} className="text-[#5EEAD4]" /> {t}</li>
            ))}
          </ul>
        </div>
        <ProductPreview />
      </div>
    </section>
  );
}

function Apps() {
  return (
    <section className="border-b border-border bg-white">
      <div className="mx-auto flex max-w-[1180px] flex-col items-center gap-4 px-5 py-8 md:flex-row md:justify-between">
        <span className="text-[13.5px] font-semibold text-muted">Works in the apps your team already uses</span>
        <ul className="flex list-none flex-wrap justify-center gap-2 p-0">
          {APPS.map((a) => (
            <li key={a} className="rounded-full border border-border bg-bg px-3.5 py-1.5 text-[13px] font-semibold text-text">{a}</li>
          ))}
        </ul>
      </div>
    </section>
  );
}

function SectionTitle({ eyebrow, title, body }: { eyebrow: string; title: string; body?: string }) {
  return (
    <div className="mx-auto max-w-[640px] text-center">
      <div className="text-[13px] font-bold uppercase tracking-[.12em] text-primary">{eyebrow}</div>
      <h2 className="mt-3 text-[32px] font-extrabold leading-tight tracking-[-0.03em] text-text sm:text-[40px]">{title}</h2>
      {body && <p className="mt-4 text-[16.5px] leading-relaxed text-muted">{body}</p>}
    </div>
  );
}

function HowItWorks() {
  return (
    <section id="how" className="scroll-mt-20 py-20 md:py-28">
      <div className="mx-auto max-w-[1180px] px-5">
        <SectionTitle eyebrow="How it works" title="From domain to inbox in three steps"
          body="Most businesses finish before their tea gets cold." />
        <ol className="mt-14 grid list-none gap-5 p-0 md:grid-cols-3">
          {STEPS.map((s, i) => (
            <li key={s.title} className="relative rounded-2xl border border-border bg-white p-7 transition hover:-translate-y-1 hover:shadow-[0_20px_40px_-20px_rgba(14,26,43,.25)]">
              <span className="absolute right-6 top-5 text-[56px] font-extrabold leading-none text-primary-soft">{i + 1}</span>
              <span className="relative grid h-12 w-12 place-items-center rounded-xl bg-primary-soft text-primary">
                <Icon name={s.icon} size={24} />
              </span>
              <h3 className="relative mt-5 text-[19px] font-extrabold text-text">{s.title}</h3>
              <p className="relative mt-2 text-[15px] leading-relaxed text-muted">{s.body}</p>
            </li>
          ))}
        </ol>
        <Reveal><SetupAnimation /></Reveal>
      </div>
    </section>
  );
}

function SetupCard() {
  return (
    <div className="w-[250px] flex-none rounded-2xl border border-border bg-white p-5 shadow-[0_30px_60px_-25px_rgba(14,26,43,.35)]">
      <div className="text-[11.5px] font-semibold uppercase tracking-[.08em] text-muted">Set up your phone</div>
      <div className="mt-1 truncate text-[15px] font-extrabold text-text">jane@{DEMO_DOMAIN}</div>
      <div className="mt-4 grid aspect-square place-items-center rounded-xl bg-bg">
        <svg viewBox="0 0 21 21" className="h-[70%] w-[70%]" aria-hidden="true">
          {QR.map(([x, y]) => <rect key={`${x}-${y}`} x={x} y={y} width="1" height="1" fill="#0E1A2B" />)}
        </svg>
      </div>
      <div className="mt-4 flex gap-2">
        <span className="flex-1 rounded-lg bg-primary py-2 text-center text-[12.5px] font-bold text-white">iPhone profile</span>
        <span className="flex-1 rounded-lg border border-border py-2 text-center text-[12.5px] font-bold text-text">Android steps</span>
      </div>
    </div>
  );
}

// A decorative QR-like pattern: finder squares in three corners plus a fixed scatter.
const QR: [number, number][] = (() => {
  const cells: [number, number][] = [];
  const finder = (ox: number, oy: number) => {
    for (let y = 0; y < 7; y++) for (let x = 0; x < 7; x++) {
      const edge = x === 0 || y === 0 || x === 6 || y === 6;
      const core = x >= 2 && x <= 4 && y >= 2 && y <= 4;
      if (edge || core) cells.push([ox + x, oy + y]);
    }
  };
  finder(0, 0); finder(14, 0); finder(0, 14);
  for (let y = 0; y < 21; y++) for (let x = 0; x < 21; x++) {
    const inFinder = (x < 8 && y < 8) || (x > 12 && y < 8) || (x < 8 && y > 12);
    if (!inFinder && (x * 7 + y * 13 + x * y) % 5 < 2) cells.push([x, y]);
  }
  return cells;
})();

function AlertCard() {
  const rows = [
    { t: "08:00", label: "All records correct", ok: true },
    { t: "11:20", label: "SPF changed at your provider", ok: false },
    { t: "11:21", label: "We emailed you the fix", ok: true },
    { t: "11:34", label: "All records correct again", ok: true },
  ];
  return (
    <div className="w-[320px] rounded-2xl border border-border bg-white p-5 shadow-[0_30px_60px_-25px_rgba(14,26,43,.35)]">
      <div className="flex items-center gap-2 text-[14px] font-extrabold text-text"><Icon name="pulse" size={18} className="text-primary" /> Today's checks</div>
      <ol className="mt-4 list-none border-l-2 border-border p-0 pl-4">
        {rows.map((r) => (
          <li key={r.t} className="relative pb-4 last:pb-0">
            <span className={`absolute -left-[23px] top-1 h-3 w-3 rounded-full ring-4 ring-white ${r.ok ? "bg-ok" : "bg-warn-strong"}`} />
            <div className="font-mono text-[11.5px] text-muted">{r.t}</div>
            <div className="text-[13.5px] font-semibold text-text">{r.label}</div>
          </li>
        ))}
      </ol>
    </div>
  );
}

const FEATURES: { eyebrow: string; title: string; body: string; points: string[]; visual: JSX.Element }[] = [
  {
    eyebrow: "DNS done for you",
    title: "The records that keep you out of spam, added for you",
    body: "Connect your Spaceship account once. We work out exactly which records your domain needs, show you every change, and add them when you approve.",
    points: ["MX, SPF, DKIM and DMARC", "Nothing changes until you approve it", "Copy-paste steps for any other provider"],
    visual: <DomainHealthCard className="w-[330px] !border-border" />,
  },
  {
    eyebrow: "Phones in a minute",
    title: "Send a link, and their phone is ready",
    body: "Each mailbox gets a private setup page with a QR code, a one-tap iPhone profile and clear steps for Android and desktop apps.",
    points: ["One-tap iPhone and Mac profile", "Setup links that expire on their own", "No server names to type"],
    visual: (
      <div className="relative flex items-end gap-5">
        <SetupCard />
        <PhoneInbox className="hidden flex-none xl:block" />
      </div>
    ),
  },
  {
    eyebrow: "Watched all day",
    title: "We notice when something breaks, before your customers do",
    body: "Records get changed by accident, often when a website is moved. We check yours all day and tell you what broke and how to fix it.",
    points: ["Checks around the clock", "Plain-language fixes", "A full history of changes"],
    visual: <AlertCard />,
  },
];

function Features() {
  return (
    <section id="features" className="scroll-mt-20 bg-white py-20 md:py-28">
      <div className="mx-auto max-w-[1180px] px-5">
        <SectionTitle eyebrow="Features" title="Everything a small business needs from email" />
        <div className="mt-16 flex flex-col gap-20 md:gap-28">
          {FEATURES.map((f, i) => (
            <Reveal key={f.title} className="grid items-center gap-10 lg:grid-cols-2">
              <div className={i % 2 ? "lg:order-2" : ""}>
                <div className="text-[13px] font-bold uppercase tracking-[.12em] text-primary">{f.eyebrow}</div>
                <h3 className="mt-3 text-[28px] font-extrabold leading-tight tracking-[-0.025em] text-text sm:text-[32px]">{f.title}</h3>
                <p className="mt-4 text-[16px] leading-relaxed text-muted">{f.body}</p>
                <ul className="mt-6 flex list-none flex-col gap-3 p-0">
                  {f.points.map((p) => (
                    <li key={p} className="flex items-center gap-3 text-[15px] font-semibold text-text">
                      <span className="grid h-6 w-6 place-items-center rounded-full bg-ok-soft text-ok"><Icon name="check" size={14} strokeWidth={2.6} /></span>
                      {p}
                    </li>
                  ))}
                </ul>
              </div>
              <div className={`flex min-h-[380px] items-center justify-center overflow-hidden rounded-3xl bg-gradient-to-br from-primary-soft via-bg to-[#E6FAF5] p-8 ${i % 2 ? "lg:order-1" : ""}`}>
                {f.visual}
              </div>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

function Plans() {
  return (
    <section id="plans" className="scroll-mt-20 py-20 md:py-28">
      <div className="mx-auto max-w-[1180px] px-5">
        <SectionTitle eyebrow="Plans" title="Start free, grow when you need to"
          body="Every plan includes DNS setup, phone setup links, spam protection and daily health checks." />
        <div className="mt-14 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {PLANS.map((p) => (
            <div key={p.name} className={`relative flex flex-col rounded-2xl border p-6 ${p.featured ? "border-primary bg-navy text-white shadow-[0_30px_60px_-25px_rgba(53,86,232,.6)]" : "border-border bg-white"}`}>
              {p.featured && <span className="absolute -top-3 left-6 rounded-full bg-primary px-3 py-1 text-[11.5px] font-bold text-white">Most popular</span>}
              <div className={`text-[20px] font-extrabold ${p.featured ? "text-white" : "text-text"}`}>{p.name}</div>
              <div className={`text-[14px] ${p.featured ? "text-navy-text" : "text-muted"}`}>{p.note}</div>
              <ul className="my-6 flex list-none flex-col gap-2.5 p-0 text-[14.5px]">
                {[`${p.domains} ${p.domains === 1 ? "domain" : "domains"}`, `${p.mailboxes} mailboxes`, `${p.storage} per mailbox`].map((l) => (
                  <li key={l} className="flex items-center gap-2">
                    <Icon name="check" size={15} strokeWidth={2.4} className={p.featured ? "text-[#5EEAD4]" : "text-ok"} /> {l}
                  </li>
                ))}
              </ul>
              <ButtonLink to="/register" variant={p.featured ? "primary" : "secondary"} className="mt-auto w-full">
                Start free trial
              </ButtonLink>
            </div>
          ))}
        </div>
        <p className="mt-6 text-center text-[13.5px] text-muted">Prices in KES for Kenya and USD elsewhere are shown when you choose a plan.</p>
      </div>
    </section>
  );
}

function Faq() {
  return (
    <section id="faq" className="scroll-mt-20 bg-white py-20 md:py-28">
      <div className="mx-auto max-w-[760px] px-5">
        <SectionTitle eyebrow="Questions" title="Good to know" />
        <div className="mt-12 flex flex-col gap-3">
          {FAQ.map((f) => (
            <details key={f.q} className="group rounded-2xl border border-border bg-bg px-6 py-5 open:bg-white">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 text-[16px] font-bold text-text [&::-webkit-details-marker]:hidden">
                {f.q}
                <span className="grid h-7 w-7 flex-none place-items-center rounded-full bg-white text-primary transition group-open:rotate-45">
                  <Icon name="plus" size={16} strokeWidth={2.2} />
                </span>
              </summary>
              <p className="mt-3 text-[15px] leading-relaxed text-muted">{f.a}</p>
            </details>
          ))}
        </div>
      </div>
    </section>
  );
}

function FinalCta() {
  return (
    <section className="px-5 py-20">
      <div className="relative mx-auto max-w-[1180px] overflow-hidden rounded-3xl bg-primary px-8 py-14 text-center md:py-20">
        <div aria-hidden className="pointer-events-none absolute -right-24 -top-24 h-[340px] w-[340px] rounded-full bg-white/15 blur-3xl" />
        <div aria-hidden className="pointer-events-none absolute -bottom-32 -left-16 h-[300px] w-[300px] rounded-full bg-[#5EEAD4]/25 blur-3xl" />
        <h2 className="relative text-[32px] font-extrabold leading-tight tracking-[-0.03em] text-white sm:text-[42px]">
          Give your business the email address it deserves.
        </h2>
        <p className="relative mx-auto mt-4 max-w-[520px] text-[16.5px] text-white/80">Try KitoMail free for 7 days. No card, no IT person, no long setup.</p>
        <div className="relative mt-8 flex flex-wrap justify-center gap-3">
          <Link to="/register" className="inline-flex min-h-[52px] items-center gap-2 rounded-[10px] bg-white px-6 text-[15.5px] font-bold text-primary-ink no-underline hover:bg-white/90">
            Start your free trial <Icon name="arrow" size={18} strokeWidth={2.2} />
          </Link>
          <Link to="/login" className="inline-flex min-h-[52px] items-center rounded-[10px] border border-white/40 px-6 text-[15.5px] font-bold text-white no-underline hover:bg-white/10">
            Sign in
          </Link>
        </div>
      </div>
    </section>
  );
}

function Footer() {
  return (
    <footer className="bg-navy">
      <div className="mx-auto flex max-w-[1180px] flex-col gap-6 px-5 py-10 md:flex-row md:items-center md:justify-between">
        <Logo />
        <nav className="flex flex-wrap gap-6">
          {NAV.map((n) => <a key={n.href} href={n.href} className="text-[14px] text-navy-text no-underline hover:text-white">{n.label}</a>)}
          <Link to="/login" className="text-[14px] text-navy-text no-underline hover:text-white">Sign in</Link>
        </nav>
      </div>
      <div className="border-t border-white/10">
        <div className="mx-auto max-w-[1180px] px-5 py-5 text-[13px] text-navy-muted">
          © {new Date().getFullYear()} Blackie Networks. Built in Kenya.
        </div>
      </div>
    </footer>
  );
}

export function LandingPage() {
  return (
    <div className="min-h-screen bg-bg">
      <Nav />
      <main>
        <Hero />
        <Apps />
        <AddressPlayground />
        <AddressStrip />
        <HowItWorks />
        <Features />
        <Security />
        <Comparison />
        <Plans />
        <Faq />
        <FinalCta />
      </main>
      <Footer />
    </div>
  );
}
