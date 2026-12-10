import { QRCodeSVG } from "qrcode.react";
import { useState, type ReactNode } from "react";
import type { SetupInfo } from "@/api/mailboxes";
import { ButtonAnchor } from "@/components/ui/Button";
import { CopyRow } from "@/components/ui/CopyField";
import { WEBMAIL_HOST, WEBMAIL_URL } from "@/lib/webmail";

type Server = { hostname: string; port: number; security: string };
export type Settings = { address: string; username: string; incoming: Server; outgoing: Server; outgoing_alternative: Server };

const NAMES = { iphone: "iPhone", android: "Android", outlook: "Outlook", mac: "Mac", thunderbird: "Thunderbird" } as const;
type Tab = keyof typeof NAMES;
const DETECTED: Record<string, Tab> = { ios: "iphone", android: "android", macos: "mac", windows: "outlook", linux: "thunderbird" };

export function settingRows(s: Settings): [string, string][] {
  return [
    ["Username", s.username],
    ["Incoming (IMAP)", s.incoming.hostname],
    ["Incoming port", `${s.incoming.port}, ${s.incoming.security}`],
    ["Outgoing (SMTP)", s.outgoing.hostname],
    ["Outgoing port", `${s.outgoing.port}, ${s.outgoing.security}`],
    ["Authentication", "Password"],
  ];
}

function howTo(tab: Tab, address: string): string[] {
  return {
    iphone: ["Tap Download profile on the phone.", "Open Settings and tap Profile Downloaded.",
      "Tap Install, then type the mailbox password.", "Open Mail. The account is ready."],
    android: ["Open the Gmail app, tap your photo, then Add another account.", "Choose Other, then type the email address.",
      "Pick IMAP and enter the settings on the left.", "Type the password and finish."],
    outlook: ["Open Outlook and choose Add account.", `Type ${address}.`,
      "Outlook finds the settings by itself. If it asks, use the ones on the left.", "Type the password."],
    mac: ["Download the profile and double-click it.", "Open System Settings, then Profiles, and install it.",
      "Type the mailbox password when asked."],
    thunderbird: ["Choose Add Mail Account.", "Type the name, address and password.",
      "Thunderbird finds the settings from your domain.", "Press Done."],
  }[tab];
}

/** The "Set up on a device" block from the MailboxSetup screen. */
export function DeviceSetupPanel({ info, qr, onDownloadProfile }:
  { info: SetupInfo; qr?: ReactNode; onDownloadProfile?: () => void }) {
  const s = info.settings as unknown as Settings;
  const [tab, setTab] = useState<Tab>(DETECTED[info.detected_platform] ?? "iphone");

  return (
    <>
      <div role="tablist" aria-label="Device" className="mb-5 inline-flex flex-wrap gap-1 rounded-xl bg-bg p-1">
        {(Object.keys(NAMES) as Tab[]).map((k) => (
          <button key={k} role="tab" aria-selected={tab === k} onClick={() => setTab(k)}
            className={`min-h-[44px] rounded-[9px] px-[18px] text-[14.5px] font-bold ${tab === k ? "bg-surface text-primary-ink shadow-sm" : "text-neutral"}`}>
            {NAMES[k]}
          </button>
        ))}
      </div>

      <div className="flex flex-wrap gap-6">
        <div className="min-w-0 flex-[1_1_400px]">
          <div className="mb-2 text-[13.5px] font-semibold text-muted">Settings to enter</div>
          <div className="overflow-hidden rounded-xl border border-border">
            {settingRows(s).map(([label, value]) => <CopyRow key={label} label={label} value={value} />)}
          </div>
          <div className="mt-2 text-[13px] text-muted">
            Outgoing alternative: port {s.outgoing_alternative.port}, {s.outgoing_alternative.security}.
          </div>
        </div>
        <div className="min-w-0 flex-[1_1_300px]">
          <div className="mb-2.5 text-[13.5px] font-semibold text-muted">Steps on {NAMES[tab]}</div>
          <ol className="m-0 mb-[18px] flex list-none flex-col gap-2.5 p-0">
            {howTo(tab, s.address).map((t, i) => (
              <li key={t} className="flex items-start gap-3 text-[14.5px]">
                <span className="grid h-6 w-6 flex-none place-items-center rounded-full bg-primary-soft text-[12.5px] font-extrabold text-primary-ink">{i + 1}</span>
                <span className="pt-px">{t}</span>
              </li>
            ))}
          </ol>
          {(tab === "iphone" || tab === "mac") && onDownloadProfile && (
            <button type="button" onClick={onDownloadProfile}
              className="mb-4 inline-flex min-h-[44px] items-center rounded-[10px] bg-primary px-[18px] text-[14.5px] font-bold text-white">
              Download profile
            </button>
          )}
          {qr}
        </div>
      </div>
      <WebmailCard address={s.address} />
    </>
  );
}

/** Reading mail in the browser: nothing to install, same address and password. */
export function WebmailCard({ address }: { address?: string }) {
  return (
    <div className="mt-6 flex flex-wrap items-center gap-4 rounded-xl border border-border bg-bg p-4">
      <div className="grid h-11 w-11 flex-none place-items-center rounded-xl bg-primary-soft text-primary-ink" aria-hidden>
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round">
          <circle cx="12" cy="12" r="9" /><path d="M3 12h18M12 3c2.5 2.6 3.8 5.6 3.8 9s-1.3 6.4-3.8 9c-2.5-2.6-3.8-5.6-3.8-9S9.5 5.6 12 3z" />
        </svg>
      </div>
      <div className="min-w-0 flex-[1_1_240px] text-sm">
        <div className="text-[15px] font-extrabold">Or read mail in the browser</div>
        <div className="text-muted">
          Nothing to install. Go to <span className="font-mono text-text">{WEBMAIL_HOST}</span> on any computer or phone
          and sign in with {address ? <span className="break-all font-mono text-text">{address}</span> : "the address"} and its password.
        </div>
      </div>
      <ButtonAnchor variant="secondary" href={WEBMAIL_URL}>Open webmail</ButtonAnchor>
    </div>
  );
}

export function QrCard({ url, children }: { url?: string; children?: ReactNode }) {
  return (
    <div className="flex items-center gap-3.5 rounded-xl border border-border p-3.5">
      {url ? (
        <div className="flex-none rounded-lg border border-border bg-white p-1">
          <QRCodeSVG value={url} size={80} aria-label="QR code that opens the setup page on a phone" role="img" />
        </div>
      ) : (
        <div aria-hidden className="grid h-[90px] w-[90px] flex-none place-items-center rounded-lg border border-dashed border-border-strong text-xs text-muted">QR</div>
      )}
      <div className="text-sm">
        <div className="text-[15px] font-extrabold">Scan with your phone</div>
        <div className="text-muted">{children ?? "Opens the setup page on the phone. The link works for 7 days."}</div>
      </div>
    </div>
  );
}
