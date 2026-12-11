import { Icon, type IconName } from "@/components/ui/Icon";
import { DEMO_DOMAIN } from "@/components/marketing/ProductPreview";

// A drawn copy of the KitoMail dashboard for the landing hero. Names, domain and figures are made up.

const SIDEBAR: { icon: IconName; label: string; active?: boolean }[] = [
  { icon: "dashboard", label: "Overview", active: true },
  { icon: "globe", label: "Domains" },
  { icon: "mail", label: "Mailboxes" },
  { icon: "pulse", label: "Activity" },
  { icon: "card", label: "Billing" },
];

const RECORDS = [
  ["MX", "Receives mail"],
  ["SPF", "Allowed senders"],
  ["DKIM", "Signed mail"],
  ["DMARC", "Spoofing policy"],
];

const PEOPLE = [
  { name: "Wanjiku Kamau", addr: "wanjiku", tone: "bg-primary-soft text-primary-ink", status: "Phone set up" },
  { name: "Orders", addr: "orders", tone: "bg-[#FFE9D2] text-[#8A4300]", status: "Phone set up" },
  { name: "Brian Otieno", addr: "brian", tone: "bg-ok-soft text-ok", status: "Link sent" },
  { name: "Accounts", addr: "accounts", tone: "bg-[#F1E8FF] text-[#6B3FC4]", status: "Phone set up" },
];

function initials(n: string) {
  return n.split(" ").map((p) => p[0]).join("").slice(0, 2).toUpperCase();
}

export function AppWindow() {
  return (
    <div className="overflow-hidden rounded-2xl border border-border-strong/80 bg-white shadow-[0_50px_100px_-30px_rgba(14,26,43,.35),0_0_0_1px_rgba(14,26,43,.02)]" aria-hidden="true">
      <div className="flex items-center gap-2 border-b border-border bg-[#F8FAFC] px-4 py-3">
        <span className="h-2.5 w-2.5 rounded-full bg-[#FF5F57]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[#FEBC2E]" />
        <span className="h-2.5 w-2.5 rounded-full bg-[#28C840]" />
        <div className="mx-auto flex items-center gap-1.5 rounded-md border border-border bg-white px-3 py-1 text-[11.5px] text-muted">
          <Icon name="lock" size={11} /> app.kitomailer.com
        </div>
        <span className="w-[46px]" />
      </div>

      <div className="flex min-h-[460px] text-left">
        <aside className="hidden w-[200px] flex-none flex-col bg-navy p-4 md:flex">
          <div className="flex items-center gap-2 px-1">
            <span className="grid h-7 w-7 place-items-center rounded-lg bg-primary text-white"><Icon name="mail" size={15} /></span>
            <span className="text-[14px] font-extrabold text-white">KitoMail</span>
          </div>
          <nav className="mt-6 flex flex-col gap-1">
            {SIDEBAR.map((s) => (
              <span key={s.label} className={`flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-[12.5px] font-semibold ${s.active ? "bg-white/10 text-white" : "text-navy-text"}`}>
                <Icon name={s.icon} size={15} /> {s.label}
              </span>
            ))}
          </nav>
          <div className="mt-auto rounded-xl bg-white/[.06] p-3">
            <div className="text-[11px] font-semibold text-navy-muted">Business plan</div>
            <div className="mt-1 text-[12px] font-bold text-white">4 of 25 mailboxes</div>
            <div className="mt-2 h-1 overflow-hidden rounded-full bg-white/10"><div className="h-full w-[16%] rounded-full bg-primary" /></div>
          </div>
        </aside>

        <div className="min-w-0 flex-1 bg-bg p-5 sm:p-6">
          <div className="flex items-center justify-between gap-3">
            <div>
              <div className="text-[11.5px] font-semibold text-muted">Overview</div>
              <div className="text-[18px] font-extrabold tracking-[-0.02em] text-text">Wanjiku Bakery</div>
            </div>
            <span className="hidden items-center gap-1.5 rounded-lg bg-primary px-3 py-2 text-[12px] font-bold text-white sm:inline-flex">
              <Icon name="plus" size={13} strokeWidth={2.4} /> New mailbox
            </span>
          </div>

          <div className="mt-4 grid grid-cols-3 gap-3">
            {[["Domain", "Healthy", "text-ok"], ["Mailboxes", "4", "text-text"], ["Sent today", "142", "text-text"]].map(([k, v, c]) => (
              <div key={k} className="rounded-xl border border-border bg-white p-3">
                <div className="text-[11px] font-semibold text-muted">{k}</div>
                <div className={`mt-0.5 text-[17px] font-extrabold ${c}`}>{v}</div>
              </div>
            ))}
          </div>

          <div className="mt-3 grid gap-3 lg:grid-cols-[1fr_1.25fr]">
            <div className="rounded-xl border border-border bg-white p-4">
              <div className="flex items-center justify-between">
                <div className="truncate text-[12.5px] font-extrabold text-text">{DEMO_DOMAIN}</div>
                <span className="flex items-center gap-1 rounded-full bg-ok-soft px-2 py-0.5 text-[10.5px] font-bold text-ok">
                  <span className="h-1.5 w-1.5 rounded-full bg-ok" /> Healthy
                </span>
              </div>
              <ul className="mt-3 flex list-none flex-col gap-1.5 p-0">
                {RECORDS.map(([t, l]) => (
                  <li key={t} className="flex items-center gap-2 rounded-lg bg-bg px-2.5 py-2">
                    <span className="w-11 font-mono text-[11px] font-medium text-primary-ink">{t}</span>
                    <span className="flex-1 truncate text-[11.5px] text-muted">{l}</span>
                    <span className="grid h-4 w-4 place-items-center rounded-full bg-ok text-white"><Icon name="check" size={10} strokeWidth={3} /></span>
                  </li>
                ))}
              </ul>
              <div className="mt-3 flex items-center gap-1.5 text-[10.5px] text-muted"><Icon name="rotate" size={11} /> Checked 4 minutes ago</div>
            </div>

            <div className="rounded-xl border border-border bg-white">
              <div className="flex items-center justify-between border-b border-border px-4 py-3">
                <div className="text-[12.5px] font-extrabold text-text">Mailboxes</div>
                <div className="text-[11px] text-muted">4 of 25</div>
              </div>
              <ul className="list-none p-0">
                {PEOPLE.map((p) => (
                  <li key={p.addr} className="flex items-center gap-3 border-b border-border px-4 py-2.5 last:border-0">
                    <span className={`grid h-7 w-7 flex-none place-items-center rounded-full text-[10.5px] font-extrabold ${p.tone}`}>{initials(p.name)}</span>
                    <div className="min-w-0 flex-1">
                      <div className="truncate text-[12px] font-bold text-text">{p.name}</div>
                      <div className="truncate font-mono text-[10.5px] text-muted">{p.addr}@{DEMO_DOMAIN}</div>
                    </div>
                    <span className={`hidden flex-none rounded-full px-2 py-0.5 text-[10.5px] font-bold sm:inline ${p.status === "Link sent" ? "bg-warn-soft text-warn" : "bg-neutral-soft text-neutral"}`}>{p.status}</span>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}

/** Small drawn webmail list for the features grid. */
export function MiniWebmail() {
  const rows = [
    ["Kamau Supplies", "Invoice 1042 for flour delivery", true],
    ["Achieng Otieno", "Cake order for Saturday", true],
    ["Umoja Sacco", "Your statement is ready", false],
  ] as const;
  return (
    <div className="w-full max-w-[340px] overflow-hidden rounded-xl border border-border bg-white shadow-[0_20px_40px_-24px_rgba(14,26,43,.35)]" aria-hidden="true">
      <div className="flex items-center gap-1.5 border-b border-border bg-[#F8FAFC] px-3 py-2 text-[10.5px] text-muted">
        <Icon name="lock" size={10} /> mail.kitomailer.com
      </div>
      <ul className="list-none p-0">
        {rows.map(([from, subj, unread]) => (
          <li key={from} className="flex items-start gap-2.5 border-b border-border px-3 py-2.5 last:border-0">
            <span className={`mt-1.5 h-1.5 w-1.5 flex-none rounded-full ${unread ? "bg-primary" : "bg-transparent"}`} />
            <div className="min-w-0">
              <div className={`truncate text-[12px] ${unread ? "font-bold text-text" : "font-semibold text-muted"}`}>{from}</div>
              <div className="truncate text-[11px] text-muted">{subj}</div>
            </div>
          </li>
        ))}
      </ul>
    </div>
  );
}
