import { createContext, useContext, useEffect, useState, type ReactNode } from "react";
import { Icon } from "@/components/ui/Icon";

export const LANGS = [
  { id: "curl", label: "cURL" },
  { id: "node", label: "Node.js" },
  { id: "python", label: "Python" },
  { id: "php", label: "PHP" },
] as const;

export type Lang = (typeof LANGS)[number]["id"];

const STORE = "kitomail-docs-lang";

/** One language choice for the whole page: picking Python on one example shows Python everywhere. */
const LangContext = createContext<{ lang: Lang; setLang: (l: Lang) => void }>({ lang: "curl", setLang: () => {} });

export function LangProvider({ children }: { children: ReactNode }) {
  // Starts as cURL on the server and in the first client render, so hydration matches; the saved choice comes after.
  const [lang, set] = useState<Lang>("curl");
  useEffect(() => {
    const saved = window.localStorage.getItem(STORE);
    if (LANGS.some((l) => l.id === saved)) set(saved as Lang);
  }, []);
  const setLang = (l: Lang) => { set(l); window.localStorage.setItem(STORE, l); };
  return <LangContext.Provider value={{ lang, setLang }}>{children}</LangContext.Provider>;
}

function CopyButton({ text }: { text: string }) {
  const [done, setDone] = useState(false);
  return (
    <button type="button" aria-label="Copy code"
      onClick={() => { void navigator.clipboard.writeText(text).then(() => { setDone(true); setTimeout(() => setDone(false), 1500); }); }}
      className="inline-flex h-8 items-center gap-1.5 rounded-md px-2.5 text-[12.5px] font-semibold text-navy-text hover:bg-white/10 hover:text-white">
      <Icon name={done ? "check" : "copy"} size={14} strokeWidth={2} /> {done ? "Copied" : "Copy"}
    </button>
  );
}

/** A dark code block with a title bar and a copy button. */
export function Code({ children, title }: { children: string; title?: string }) {
  return (
    <div className="my-5 overflow-hidden rounded-xl border border-[#1E2B4A] bg-[#0B1424]">
      <div className="flex items-center justify-between border-b border-white/10 pl-4 pr-1.5">
        <span className="py-2 text-[12.5px] font-semibold text-navy-muted">{title ?? ""}</span>
        <CopyButton text={children} />
      </div>
      <pre className="m-0 overflow-x-auto p-4 text-[13px] leading-[1.65] text-[#DCE3F5]"><code className="font-mono">{children}</code></pre>
    </div>
  );
}

/** The same example in each language, with tabs. */
export function CodeTabs({ samples, title }: { samples: Partial<Record<Lang, string>>; title?: string }) {
  const { lang, setLang } = useContext(LangContext);
  const available = LANGS.filter((l) => samples[l.id]);
  const shown = samples[lang] ? lang : available[0].id;
  const text = samples[shown] ?? "";
  return (
    <div className="my-5 overflow-hidden rounded-xl border border-[#1E2B4A] bg-[#0B1424]">
      <div className="flex items-center justify-between gap-2 border-b border-white/10 pl-1.5 pr-1.5">
        <div role="tablist" aria-label={title ?? "Language"} className="flex min-w-0 overflow-x-auto">
          {available.map((l) => (
            <button key={l.id} type="button" role="tab" aria-selected={l.id === shown} onClick={() => setLang(l.id)}
              className={`whitespace-nowrap border-b-2 px-3 py-2.5 text-[12.5px] font-semibold transition ${l.id === shown ? "border-[#7C9BFF] text-white" : "border-transparent text-navy-muted hover:text-white"}`}>
              {l.label}
            </button>
          ))}
        </div>
        <CopyButton text={text} />
      </div>
      <pre className="m-0 overflow-x-auto p-4 text-[13px] leading-[1.65] text-[#DCE3F5]"><code className="font-mono">{text}</code></pre>
    </div>
  );
}
