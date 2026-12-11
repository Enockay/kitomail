import { useState, type ReactNode } from "react";
import { Link } from "react-router-dom";

export type Bar = { key: string; axis: string; value: number; tip: string };

/** Vertical bars for one series over time. Hover (or focus) a column for its exact value. */
export function BarChart({ data, format, height = 180, label }:
  { data: Bar[]; format: (v: number) => string; height?: number; label: string }) {
  const [hover, setHover] = useState<number | null>(null);
  const max = niceMax(Math.max(0, ...data.map((d) => d.value)));
  const ticks = [max, max / 2, 0];
  const every = Math.ceil(data.length / 6);
  const active = hover === null ? null : data[hover];
  return (
    <figure className="m-0" aria-label={label}>
      <div className="flex gap-3">
        <div className="relative flex-none text-right text-[11.5px] tabular-nums text-muted" style={{ height, width: 58 }}>
          {ticks.map((t, i) => (
            <span key={i} className="absolute right-0 -translate-y-1/2" style={{ top: `${(i / 2) * 100}%` }}>{format(t)}</span>
          ))}
        </div>
        <div className="relative min-w-0 flex-1" style={{ height }} onMouseLeave={() => setHover(null)}>
          {ticks.map((_, i) => (
            <div key={i} className={`absolute inset-x-0 ${i === 2 ? "border-t border-border-strong" : "border-t border-dashed border-border"}`}
              style={{ top: `${(i / 2) * 100}%` }} />
          ))}
          <div className="absolute inset-0 flex items-end gap-[2px]">
            {data.map((d, i) => (
              <button key={d.key} type="button" aria-label={d.tip}
                onMouseEnter={() => setHover(i)} onFocus={() => setHover(i)} onBlur={() => setHover(null)}
                className="group flex h-full min-w-0 flex-1 items-end outline-none">
                <span className={`block w-full rounded-t-[4px] transition-colors ${hover === i ? "bg-primary-ink" : "bg-primary"}`}
                  style={{ height: d.value > 0 ? `max(3px, ${(d.value / max) * 100}%)` : 0 }} />
              </button>
            ))}
          </div>
          {active && hover !== null && (
            <div className="pointer-events-none absolute -top-2 z-10 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-lg bg-navy px-2.5 py-1.5 text-[12.5px] text-white shadow-lg"
              style={{ left: `${((hover + 0.5) / data.length) * 100}%` }}>
              <div className="font-bold">{format(active.value)}</div>
              <div className="text-white/70">{active.tip}</div>
            </div>
          )}
        </div>
      </div>
      <div className="mt-2 flex gap-[2px] pl-[70px] text-[11.5px] text-muted">
        {data.map((d, i) => (
          <span key={d.key} className="min-w-0 flex-1 overflow-visible whitespace-nowrap text-center">
            {i % every === 0 || i === data.length - 1 ? d.axis : ""}
          </span>
        ))}
      </div>
      <table className="sr-only">
        <caption>{label}</caption>
        <tbody>{data.map((d) => <tr key={d.key}><th>{d.tip}</th><td>{format(d.value)}</td></tr>)}</tbody>
      </table>
    </figure>
  );
}

function niceMax(v: number): number {
  if (v <= 0) return 4;
  const pow = 10 ** Math.floor(Math.log10(v));
  for (const m of [1, 2, 2.5, 5, 10]) if (m * pow >= v) return m * pow;
  return 10 * pow;
}

/** Horizontal bars, one per row, labelled with name and value. */
export function BarList({ rows, empty = "Nothing yet" }:
  { rows: { key: string; label: ReactNode; value: number; display?: string; to?: string; tone?: string }[]; empty?: string }) {
  const max = Math.max(1, ...rows.map((r) => r.value));
  if (rows.length === 0) return <p className="text-[14px] text-muted">{empty}</p>;
  return (
    <ul className="m-0 flex list-none flex-col gap-3 p-0">
      {rows.map((r) => {
        const body = (
          <>
            <div className="flex items-baseline justify-between gap-3 text-[14px]">
              <span className="min-w-0 truncate font-semibold text-text">{r.label}</span>
              <span className="flex-none font-bold tabular-nums text-text">{r.display ?? r.value}</span>
            </div>
            <div className="mt-1.5 h-2 rounded-full bg-bg">
              <div className={`h-2 rounded-full ${r.tone ?? "bg-primary"}`}
                style={{ width: r.value > 0 ? `max(6px, ${(r.value / max) * 100}%)` : 0 }} />
            </div>
          </>
        );
        return <li key={r.key}>{r.to ? <Link to={r.to} className="block no-underline hover:opacity-80">{body}</Link> : body}</li>;
      })}
    </ul>
  );
}

/** A headline number with a short trend line under it. */
export function Kpi({ label, value, note, trend, to, icon }:
  { label: string; value: ReactNode; note?: ReactNode; trend?: number | null; to?: string; icon?: ReactNode }) {
  const body = (
    <>
      <div className="flex items-center justify-between gap-2">
        <span className="text-[13px] font-semibold text-muted">{label}</span>
        {icon && <span className="grid h-9 w-9 place-items-center rounded-[10px] bg-primary-soft text-primary-ink">{icon}</span>}
      </div>
      <div className="mt-2 text-[28px] font-extrabold leading-none tracking-[-0.02em] text-text">{value}</div>
      <div className="mt-2 flex flex-wrap items-center gap-2 text-[13px] text-muted">
        {trend !== undefined && trend !== null && (
          <span className={`rounded-full px-2 py-0.5 text-[12px] font-bold ${trend > 0 ? "bg-ok-soft text-ok" : trend < 0 ? "bg-danger-soft text-danger" : "bg-bg text-muted"}`}>
            {trend > 0 ? "▲" : trend < 0 ? "▼" : "•"} {Math.abs(trend)}%
          </span>
        )}
        {note}
      </div>
    </>
  );
  return to
    ? <Link to={to} className="card block text-text no-underline transition hover:border-border-strong hover:shadow-sm">{body}</Link>
    : <div className="card">{body}</div>;
}
