import { Icon, type IconName } from "@/components/ui/Icon";

// Drawn product mock-ups for the landing page and the sign-in panel. The domain and names are made up.
export const DEMO_DOMAIN = "wanjikubakery.co.ke";

const RECORDS = [
  { type: "MX", label: "Receives mail" },
  { type: "SPF", label: "Allowed senders" },
  { type: "DKIM", label: "Signed mail" },
  { type: "DMARC", label: "Spoofing policy" },
];

export function DomainHealthCard({ className = "" }: { className?: string }) {
  return (
    <div className={`rounded-2xl border border-white/10 bg-white p-5 shadow-[0_30px_60px_-20px_rgba(4,10,30,.55)] ${className}`}>
      <div className="flex items-center justify-between gap-3">
        <div className="min-w-0">
          <div className="text-[11.5px] font-semibold uppercase tracking-[.08em] text-muted">Domain</div>
          <div className="truncate text-[15.5px] font-extrabold text-text">{DEMO_DOMAIN}</div>
        </div>
        <span className="inline-flex flex-none items-center gap-1.5 rounded-full bg-ok-soft px-2.5 py-1 text-[12px] font-bold text-ok">
          <span className="h-1.5 w-1.5 rounded-full bg-ok" /> Healthy
        </span>
      </div>
      <ul className="mt-4 flex list-none flex-col gap-2 p-0">
        {RECORDS.map((r, i) => (
          <li key={r.type} className="flex items-center gap-3 rounded-xl bg-bg px-3 py-2.5"
            style={{ animation: `km-rise .5s ${0.15 + i * 0.12}s both` }}>
            <span className="w-[52px] font-mono text-[12.5px] font-medium text-primary-ink">{r.type}</span>
            <span className="flex-1 text-[13px] text-muted">{r.label}</span>
            <span className="grid h-5 w-5 place-items-center rounded-full bg-ok text-white">
              <Icon name="check" size={12} strokeWidth={3} />
            </span>
          </li>
        ))}
      </ul>
      <div className="mt-4 flex items-center gap-2 text-[12px] text-muted">
        <Icon name="rotate" size={14} /> Checked 4 minutes ago
      </div>
    </div>
  );
}

const MAIL = [
  { from: "Kamau Supplies", subject: "Invoice 1042 for flour delivery", time: "09:41", initials: "KS", tone: "bg-[#FFE4C7] text-[#9A4B00]" },
  { from: "Achieng Otieno", subject: "Cake order for Saturday", time: "09:12", initials: "AO", tone: "bg-primary-soft text-primary-ink" },
  { from: "KitoMail", subject: "Your phone is set up", time: "08:55", initials: "K", tone: "bg-ok-soft text-ok" },
];

export function PhoneInbox({ className = "" }: { className?: string }) {
  return (
    <div className={`w-[230px] rounded-[34px] border-[7px] border-[#0A1322] bg-[#0A1322] shadow-[0_30px_60px_-15px_rgba(4,10,30,.6)] ${className}`}>
      <div className="overflow-hidden rounded-[27px] bg-white">
        <div className="flex items-center justify-between px-5 pb-1 pt-2.5 text-[10.5px] font-bold text-text">
          <span>9:41</span>
          <span className="h-[18px] w-[64px] rounded-full bg-[#0A1322]" />
          <span className="flex gap-0.5"><i className="h-2 w-3 rounded-sm bg-text" /></span>
        </div>
        <div className="px-4 pb-1 pt-2">
          <div className="text-[19px] font-extrabold tracking-[-0.02em] text-text">Inbox</div>
          <div className="truncate text-[11px] text-muted">jane@{DEMO_DOMAIN}</div>
        </div>
        <ul className="list-none p-0 pb-3">
          {MAIL.map((m, i) => (
            <li key={m.from} className="flex gap-2.5 border-t border-border px-4 py-2.5"
              style={{ animation: `km-rise .5s ${0.5 + i * 0.15}s both` }}>
              <span className={`grid h-8 w-8 flex-none place-items-center rounded-full text-[11px] font-extrabold ${m.tone}`}>
                {m.initials}
              </span>
              <div className="min-w-0 flex-1">
                <div className="flex items-baseline justify-between gap-2">
                  <span className="truncate text-[12px] font-bold text-text">{m.from}</span>
                  <span className="flex-none text-[10px] text-muted">{m.time}</span>
                </div>
                <div className="truncate text-[11px] text-muted">{m.subject}</div>
              </div>
            </li>
          ))}
        </ul>
      </div>
    </div>
  );
}

export function Badge({ icon, children, className = "" }: { icon: IconName; children: string; className?: string }) {
  return (
    <div className={`inline-flex items-center gap-2 rounded-xl border border-border bg-white px-3 py-2 text-[12.5px] font-bold text-text shadow-[0_12px_30px_-10px_rgba(4,10,30,.35)] ${className}`}>
      <span className="grid h-6 w-6 place-items-center rounded-lg bg-primary-soft text-primary"><Icon name={icon} size={14} strokeWidth={2.2} /></span>
      {children}
    </div>
  );
}

/** Health card, phone and two floating badges, composed for a dark or light backdrop. */
export function ProductPreview({ className = "" }: { className?: string }) {
  return (
    <div className={`relative mx-auto h-[440px] w-full max-w-[520px] ${className}`} aria-hidden="true">
      <DomainHealthCard className="absolute left-0 top-6 w-[300px] km-float" />
      <PhoneInbox className="absolute bottom-0 right-0 km-float-late" />
      <Badge icon="shield" className="absolute left-[38%] top-0 km-float-late">DKIM signed</Badge>
      <Badge icon="phone" className="absolute bottom-0 left-10 km-float">Phone set up in 58s</Badge>
    </div>
  );
}
