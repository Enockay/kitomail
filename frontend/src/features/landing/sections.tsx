import { useEffect, useRef, useState, type ReactNode } from "react";
import { Icon, type IconName } from "@/components/ui/Icon";

// Extra landing sections. Everything here describes what the product does today; no invented customers or numbers.

/** Adds km-in once the element scrolls into view, so .km-reveal sections rise in. */
export function Reveal({ children, className = "", delay = 0 }: { children: ReactNode; className?: string; delay?: number }) {
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => {
      if (e.isIntersecting) { el.classList.add("km-in"); io.disconnect(); }
    }, { threshold: 0.15 });
    io.observe(el);
    return () => io.disconnect();
  }, []);
  return <div ref={ref} className={`km-reveal ${className}`} style={{ transitionDelay: `${delay}ms` }}>{children}</div>;
}

function useInView<T extends Element>(threshold = 0.3) {
  const ref = useRef<T>(null);
  const [inView, setInView] = useState(false);
  useEffect(() => {
    const el = ref.current;
    if (!el) return;
    const io = new IntersectionObserver(([e]) => setInView(e.isIntersecting), { threshold });
    io.observe(el);
    return () => io.disconnect();
  }, [threshold]);
  return [ref, inView] as const;
}

/* ---------- Try your address ---------- */

const ENDINGS = [".co.ke", ".com", ".ke"];
const NAMES = ["info", "orders", "jane"];

function slug(v: string) {
  return v.toLowerCase().normalize("NFKD").replace(/[^a-z0-9-]/g, "").replace(/^-+|-+$/g, "").slice(0, 40);
}

export function AddressPlayground() {
  const [business, setBusiness] = useState("Wanjiku Bakery");
  const [ending, setEnding] = useState(ENDINGS[0]);
  const [local, setLocal] = useState(NAMES[0]);
  const domain = (slug(business) || "yourbusiness") + ending;
  const address = `${local}@${domain}`;
  const display = business.trim() || "Your Business";
  const free = `${(slug(business) || "yourbusiness").slice(0, 14)}2019@freemail.com`;

  return (
    <section id="try" className="relative scroll-mt-20 overflow-hidden py-20 md:py-28">
      <div className="mx-auto grid max-w-[1180px] items-center gap-12 px-5 lg:grid-cols-[1fr_1.1fr]">
        <Reveal>
          <div className="text-[13px] font-bold uppercase tracking-[.12em] text-primary">Try it</div>
          <h2 className="mt-3 text-[32px] font-extrabold leading-tight tracking-[-0.03em] text-text sm:text-[40px]">
            See your new address
          </h2>
          <p className="mt-4 text-[16.5px] leading-relaxed text-muted">
            Customers trust an address on your own name. Type your business and see how your emails will look.
          </p>
          <label className="mt-8 block">
            <span className="mb-1.5 block text-[13.5px] font-semibold text-muted">Business name</span>
            <input className="input !py-3.5 !text-[16px]" value={business} maxLength={40}
              onChange={(e) => setBusiness(e.target.value)} placeholder="Your business name" />
          </label>
          <div className="mt-5 flex flex-wrap items-center gap-x-6 gap-y-3">
            <Chips label="Name" options={NAMES} value={local} onChange={setLocal} />
            <Chips label="Ending" options={ENDINGS} value={ending} onChange={setEnding} />
          </div>
        </Reveal>

        <Reveal delay={120}>
          <div className="relative">
            <div aria-hidden className="absolute -inset-6 rounded-[32px] bg-gradient-to-br from-primary-soft via-white to-[#E6FAF5]" />
            <div className="relative rounded-2xl border border-border bg-white p-6 shadow-[0_30px_60px_-25px_rgba(14,26,43,.35)]">
              <div className="flex items-center gap-2 border-b border-border pb-4">
                <span className="h-3 w-3 rounded-full bg-[#FF5F57]" /><span className="h-3 w-3 rounded-full bg-[#FEBC2E]" /><span className="h-3 w-3 rounded-full bg-[#28C840]" />
                <span className="ml-3 text-[13px] font-semibold text-muted">New message</span>
              </div>
              <dl className="m-0 text-[14.5px]">
                <div className="flex gap-3 border-b border-border py-3">
                  <dt className="w-16 flex-none text-muted">From</dt>
                  <dd className="m-0 min-w-0 font-semibold text-text">
                    <span className="truncate">{display} </span>
                    <span className="break-all font-mono text-[13.5px] text-primary-ink">&lt;{address}&gt;</span>
                    <span className="km-caret ml-0.5 inline-block h-4 w-[2px] translate-y-0.5 bg-primary" />
                  </dd>
                </div>
                <div className="flex gap-3 border-b border-border py-3">
                  <dt className="w-16 flex-none text-muted">To</dt><dd className="m-0 text-text">customer@example.com</dd>
                </div>
                <div className="flex gap-3 py-3">
                  <dt className="w-16 flex-none text-muted">Subject</dt><dd className="m-0 font-semibold text-text">Your order is confirmed</dd>
                </div>
              </dl>
              <div className="mt-2 rounded-xl bg-bg p-4 text-[14px] leading-relaxed text-muted">
                Thank you for your order. We will deliver it on Saturday morning.<br />
                <span className="font-semibold text-text">{display}</span>
              </div>
              <div className="mt-5 grid gap-3 sm:grid-cols-2">
                <Compare good label="With KitoMail" value={address} />
                <Compare label="Without" value={free} />
              </div>
            </div>
          </div>
        </Reveal>
      </div>
    </section>
  );
}

function Chips({ label, options, value, onChange }:
  { label: string; options: string[]; value: string; onChange: (v: string) => void }) {
  return (
    <div className="flex items-center gap-2" role="radiogroup" aria-label={label}>
      <span className="text-[13px] font-semibold text-muted">{label}</span>
      {options.map((o) => (
        <button key={o} type="button" role="radio" aria-checked={o === value} onClick={() => onChange(o)}
          className={`rounded-full border px-3 py-1.5 font-mono text-[13px] font-medium transition ${o === value
            ? "border-primary bg-primary text-white" : "border-border-strong bg-white text-text hover:border-primary"}`}>
          {o}
        </button>
      ))}
    </div>
  );
}

function Compare({ label, value, good }: { label: string; value: string; good?: boolean }) {
  return (
    <div className={`rounded-xl border p-3 ${good ? "border-ok/30 bg-ok-soft" : "border-border bg-white"}`}>
      <div className={`flex items-center gap-1.5 text-[12px] font-bold ${good ? "text-ok" : "text-muted"}`}>
        <Icon name={good ? "check" : "pause"} size={13} strokeWidth={2.6} /> {label}
      </div>
      <div className={`mt-1 truncate font-mono text-[12.5px] ${good ? "text-text" : "text-muted line-through decoration-muted/40"}`}>{value}</div>
    </div>
  );
}

/* ---------- Example addresses strip ---------- */

const EXAMPLES = [
  ["Bakery", "orders@mamambogabakery.co.ke"], ["Dental clinic", "frontdesk@smiledental.co.ke"],
  ["School", "admissions@hillcrestschool.ac.ke"], ["Hardware", "sales@kisumuhardware.co.ke"],
  ["Savings group", "accounts@umojasacco.co.ke"], ["Holiday cottages", "bookings@dianicottages.com"],
  ["Law firm", "office@mwangiadvocates.co.ke"], ["Farm produce", "hello@kilimofresh.ke"],
  ["Solar installer", "quotes@eldoretsolar.co.ke"], ["Salon", "book@nyotasalon.co.ke"],
];

export function AddressStrip() {
  const row = [...EXAMPLES, ...EXAMPLES];
  return (
    <section className="overflow-hidden border-y border-border bg-white py-6" aria-label="Example addresses">
      <div className="km-marquee flex w-max gap-3">
        {row.map(([kind, addr], i) => (
          <div key={i} className="flex items-center gap-3 rounded-full border border-border bg-bg py-2 pl-2 pr-4">
            <span className="rounded-full bg-white px-2.5 py-1 text-[11.5px] font-bold text-muted">{kind}</span>
            <span className="whitespace-nowrap font-mono text-[13px] text-text">{addr}</span>
          </div>
        ))}
      </div>
    </section>
  );
}

/* ---------- Live setup animation ---------- */

const SETUP = [
  "Connected to your Spaceship account",
  "MX record added: mail now comes to KitoMail",
  "SPF record added: our servers may send for you",
  "DKIM key published: your mail is signed",
  "DMARC policy added: spoofing is reported",
  "All records checked from the internet",
];

export function SetupAnimation() {
  const [ref, inView] = useInView<HTMLDivElement>();
  const [done, setDone] = useState(0);
  useEffect(() => {
    if (!inView) return;
    if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) { setDone(SETUP.length); return; }
    const t = setInterval(() => setDone((d) => (d > SETUP.length + 2 ? 0 : d + 1)), 900);
    return () => clearInterval(t);
  }, [inView]);
  const finished = done >= SETUP.length;

  return (
    <div ref={ref} className="relative mx-auto mt-14 max-w-[720px] overflow-hidden rounded-2xl border border-[#22324A] bg-navy p-6 text-left shadow-[0_30px_60px_-25px_rgba(14,26,43,.6)] sm:p-8">
      <div aria-hidden className="km-glow pointer-events-none absolute -right-20 -top-24 h-[260px] w-[260px] rounded-full bg-primary/30 blur-3xl" />
      <div className="relative flex items-center justify-between gap-4">
        <div>
          <div className="text-[12px] font-semibold uppercase tracking-[.1em] text-navy-muted">Setting up</div>
          <div className="font-mono text-[15px] text-white">wanjikubakery.co.ke</div>
        </div>
        <span className={`rounded-full px-3 py-1 text-[12px] font-bold transition ${finished ? "bg-ok-soft text-ok" : "bg-white/10 text-[#C9D4FF]"}`}>
          {finished ? "Ready for mail" : `${Math.min(done, SETUP.length)} of ${SETUP.length}`}
        </span>
      </div>
      <div className="relative mt-4 h-1.5 overflow-hidden rounded-full bg-white/10">
        <div className="h-full rounded-full bg-gradient-to-r from-primary to-[#5EEAD4] transition-all duration-700"
          style={{ width: `${(Math.min(done, SETUP.length) / SETUP.length) * 100}%` }} />
      </div>
      <ol className="relative mt-5 flex list-none flex-col gap-2.5 p-0">
        {SETUP.map((s, i) => {
          const state = i < done ? "done" : i === done ? "busy" : "wait";
          return (
            <li key={s} className={`flex items-center gap-3 text-[14.5px] transition ${state === "wait" ? "text-white/35" : "text-white"}`}>
              <span className={`grid h-6 w-6 flex-none place-items-center rounded-full ${state === "done" ? "bg-ok text-white" : state === "busy" ? "border-2 border-[#A9BCFF] border-t-transparent animate-spin" : "border border-white/20"}`}>
                {state === "done" && <Icon name="check" size={13} strokeWidth={3} />}
              </span>
              {s}
            </li>
          );
        })}
      </ol>
    </div>
  );
}

/* ---------- Security bento ---------- */

const SECURITY: { icon: IconName; title: string; body: string; wide?: boolean }[] = [
  { icon: "shield", title: "Every message signed", body: "Outgoing mail carries a DKIM signature, so Gmail and Outlook can tell it really came from you and spoofers cannot pass as you.", wide: true },
  { icon: "lock", title: "Encrypted logins", body: "Mail apps can only sign in over an encrypted connection, with certificates that renew on their own." },
  { icon: "search", title: "Spam filtered", body: "Every incoming message is scanned before it reaches the inbox." },
  { icon: "card", title: "Your DNS keys stay locked", body: "Provider API keys are stored encrypted and only used to change the records you approved." },
  { icon: "pulse", title: "A record of every change", body: "Who added a mailbox, changed a password or approved DNS: it is all in the activity log." },
];

export function Security() {
  return (
    <section id="security" className="relative scroll-mt-20 overflow-hidden bg-navy py-20 md:py-28">
      <div aria-hidden className="km-glow pointer-events-none absolute -left-32 top-10 h-[420px] w-[420px] rounded-full bg-primary/25 blur-3xl" />
      <div aria-hidden className="pointer-events-none absolute inset-0 opacity-[.06]"
        style={{ backgroundImage: "radial-gradient(#fff 1px, transparent 1px)", backgroundSize: "22px 22px" }} />
      <div className="relative mx-auto max-w-[1180px] px-5">
        <Reveal className="mx-auto max-w-[640px] text-center">
          <div className="text-[13px] font-bold uppercase tracking-[.12em] text-[#A9BCFF]">Security</div>
          <h2 className="mt-3 text-[32px] font-extrabold leading-tight tracking-[-0.03em] text-white sm:text-[40px]">Built so your mail is trusted</h2>
          <p className="mt-4 text-[16.5px] leading-relaxed text-navy-text">The protections big providers use, switched on for every domain from day one.</p>
        </Reveal>
        <div className="mt-14 grid gap-4 md:grid-cols-3">
          {SECURITY.map((s, i) => (
            <Reveal key={s.title} delay={i * 80} className={s.wide ? "md:col-span-2" : ""}>
              <div className="group h-full rounded-2xl border border-white/10 bg-white/[.04] p-7 transition hover:border-white/20 hover:bg-white/[.07]">
                <span className="grid h-11 w-11 place-items-center rounded-xl bg-gradient-to-br from-primary to-[#5EEAD4]/80 text-white shadow-[0_10px_30px_-10px_rgba(53,86,232,.8)]">
                  <Icon name={s.icon} size={22} />
                </span>
                <h3 className="mt-5 text-[18px] font-extrabold text-white">{s.title}</h3>
                <p className="mt-2 text-[15px] leading-relaxed text-navy-text">{s.body}</p>
              </div>
            </Reveal>
          ))}
        </div>
      </div>
    </section>
  );
}

/* ---------- Comparison ---------- */

const ROWS = [
  ["DNS records", "Worked out and added for you, after you approve", "Look up MX, SPF, DKIM and DMARC and type them in yourself"],
  ["Phones and laptops", "A link with a QR code and a one-tap iPhone profile", "Server names, ports and security settings on every device"],
  ["When something breaks", "We check all day and tell you what to fix", "You find out when customers say your mail bounced"],
  ["Time to working email", "Minutes", "An afternoon, if nothing goes wrong"],
];

export function Comparison() {
  return (
    <section id="compare" className="scroll-mt-20 bg-white py-20 md:py-28">
      <div className="mx-auto max-w-[980px] px-5">
        <Reveal className="mx-auto max-w-[640px] text-center">
          <div className="text-[13px] font-bold uppercase tracking-[.12em] text-primary">Why KitoMail</div>
          <h2 className="mt-3 text-[32px] font-extrabold leading-tight tracking-[-0.03em] text-text sm:text-[40px]">The hard parts, done for you</h2>
        </Reveal>
        <Reveal delay={100}>
          <div className="mt-12 overflow-x-auto rounded-2xl border border-border"><div className="min-w-[640px]">
            <div className="grid grid-cols-[1fr_1.3fr_1.3fr] bg-bg text-[13px] font-bold uppercase tracking-[.06em] text-muted">
              <div className="p-4" />
              <div className="flex items-center gap-2 border-l border-border bg-primary-soft p-4 text-primary-ink"><Icon name="mail" size={16} /> KitoMail</div>
              <div className="border-l border-border p-4">On your own</div>
            </div>
            {ROWS.map(([what, us, them]) => (
              <div key={what} className="grid grid-cols-[1fr_1.3fr_1.3fr] border-t border-border text-[14.5px]">
                <div className="p-4 font-bold text-text">{what}</div>
                <div className="flex gap-2 border-l border-border bg-primary-soft/40 p-4 text-text">
                  <Icon name="check" size={16} strokeWidth={2.6} className="mt-0.5 flex-none text-ok" />{us}
                </div>
                <div className="border-l border-border p-4 text-muted">{them}</div>
              </div>
            ))}
          </div></div>
        </Reveal>
      </div>
    </section>
  );
}
