import { useMutation } from "@tanstack/react-query";
import { createContext, useContext, useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { errorMessage } from "@/api/client";
import { SUPPORT_EMAIL, supportApi, TOPICS, type SupportOut } from "@/api/support";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { Button } from "@/components/ui/Button";
import { Dialog } from "@/components/ui/Dialog";
import { Field, Select } from "@/components/ui/Field";
import { Icon } from "@/components/ui/Icon";

type Kind = "question" | "idea";
const SupportContext = createContext<(kind: Kind) => void>(() => {});

/** Opens the Contact us or Suggest an improvement form from anywhere inside the app. */
export function useSupport() {
  return useContext(SupportContext);
}

export function SupportProvider({ children }: { children: ReactNode }) {
  const [kind, setKind] = useState<Kind | null>(null);
  return (
    <SupportContext.Provider value={setKind}>
      {children}
      <SupportButton onOpen={setKind} />
      {kind && <ContactDialog kind={kind} onClose={() => setKind(null)} />}
    </SupportContext.Provider>
  );
}

function SupportButton({ onOpen }: { onOpen: (kind: Kind) => void }) {
  const [open, setOpen] = useState(false);
  const navigate = useNavigate();
  const ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const away = (e: MouseEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const esc = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    document.addEventListener("mousedown", away);
    document.addEventListener("keydown", esc);
    return () => { document.removeEventListener("mousedown", away); document.removeEventListener("keydown", esc); };
  }, [open]);
  const go = (fn: () => void) => () => { setOpen(false); fn(); };
  const items: [string, string, () => void][] = [
    ["book", "Find answers", go(() => navigate("/help"))],
    ["chat", "Contact us", go(() => onOpen("question"))],
    ["idea", "Suggest an improvement", go(() => onOpen("idea"))],
    ["help", "Support page", go(() => navigate("/support"))],
  ];
  return (
    <div ref={ref} className="fixed bottom-5 right-5 z-40 flex flex-col items-end gap-3 print:hidden">
      {open && (
        <div role="menu" aria-label="Support" className="w-[250px] overflow-hidden rounded-2xl border border-border bg-surface py-2 shadow-xl">
          {items.map(([icon, label, act]) => (
            <button key={label} type="button" role="menuitem" onClick={act}
              className="flex w-full items-center gap-3 px-4 py-2.5 text-left text-[15px] font-semibold text-text hover:bg-bg focus:bg-bg focus:outline-none">
              <Icon name={icon as "help"} size={18} className="text-muted" /> {label}
            </button>
          ))}
        </div>
      )}
      <button type="button" aria-haspopup="menu" aria-expanded={open} onClick={() => setOpen((o) => !o)}
        className={`flex items-center gap-2 rounded-full px-5 py-3 text-[14px] font-extrabold uppercase tracking-[0.06em] text-white shadow-lg transition ${open ? "bg-[#5B6A82] hover:bg-[#4F5D74]" : "bg-navy hover:bg-[#1A2B44]"}`}>
        <Icon name={open ? "close" : "help"} size={19} /> {open ? "Close" : "Support"}
      </button>
    </div>
  );
}

function ContactDialog({ kind, onClose }: { kind: Kind; onClose: () => void }) {
  const idea = kind === "idea";
  const location = useLocation();
  const [topic, setTopic] = useState<string>("other");
  const [subject, setSubject] = useState("");
  const [message, setMessage] = useState("");
  const [sent, setSent] = useState<SupportOut | null>(null);
  const send = useMutation({
    mutationFn: () => supportApi.send({ kind, topic: topic as "other", subject: subject.trim(), message: message.trim(),
      page: location.pathname + location.search }),
    onSuccess: setSent,
  });
  const valid = subject.trim().length >= 3 && message.trim().length >= 10;
  const submit = (e: FormEvent) => { e.preventDefault(); if (valid) send.mutate(); };
  if (sent) {
    return (
      <Dialog open onClose={onClose} title={idea ? "Thank you for your idea" : "Message sent"}>
        <p className="mt-0 text-[15px] text-muted">
          {idea ? "We read every suggestion and use them to decide what to build next."
            : "We'll reply by email. A copy of your message is on its way to your inbox."}
        </p>
        <p className="text-[15px]">Reference: <b className="font-mono">{sent.number}</b></p>
        <div className="flex justify-end"><Button onClick={onClose}>Done</Button></div>
      </Dialog>
    );
  }
  return (
    <Dialog open onClose={onClose} title={idea ? "Suggest an improvement" : "Contact us"}>
      <form onSubmit={submit} className="flex flex-col gap-4">
        <p className="m-0 text-[14.5px] text-muted">
          {idea ? "What would make KitoMail better for you? Tell us what you were trying to do."
            : <>Tell us what's happening and we'll reply by email. You can also write to <a href={`mailto:${SUPPORT_EMAIL}`}>{SUPPORT_EMAIL}</a>.</>}
        </p>
        {!idea && (
          <Select label="Topic" value={topic} onChange={(e) => setTopic(e.target.value)}>
            {TOPICS.map(([v, l]) => <option key={v} value={v}>{l}</option>)}
          </Select>
        )}
        <Field label={idea ? "Your idea in a few words" : "Subject"} name="subject" value={subject} maxLength={200}
          onChange={(e) => setSubject(e.target.value)} placeholder={idea ? "e.g. Dark mode in webmail" : "e.g. My domain is stuck on verifying"} />
        <label className="block">
          <span className="mb-1.5 block text-[13.5px] font-semibold text-muted">{idea ? "Tell us more" : "Message"}</span>
          <textarea className="input min-h-[140px] w-full resize-y py-2.5" value={message} maxLength={5000}
            onChange={(e) => setMessage(e.target.value)}
            placeholder={idea ? "What would it help you do?" : "What happened, and what did you expect? Include any error message you saw."} />
          <span className="mt-1 block text-[12.5px] text-muted">{message.trim().length < 10 ? "At least 10 characters." : `${message.length.toLocaleString()} / 5,000`}</span>
        </label>
        {send.isError && <InlineAlert>{errorMessage(send.error)}</InlineAlert>}
        <div className="flex justify-end gap-2">
          <Button type="button" variant="secondary" onClick={onClose}>Cancel</Button>
          <Button type="submit" disabled={!valid} loading={send.isPending}>{idea ? "Send idea" : "Send message"}</Button>
        </div>
      </form>
    </Dialog>
  );
}
