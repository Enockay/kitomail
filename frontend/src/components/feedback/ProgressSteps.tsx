export function ProgressSteps({ steps, current, error }: { steps: string[]; current: number; error?: boolean }) {
  return (
    <ol className="m-0 flex list-none flex-wrap items-center gap-y-2 p-0" aria-label="Progress">
      {steps.map((s, i) => {
        const state = i < current ? "done" : i === current ? (error ? "error" : "now") : "todo";
        const badge = { done: "bg-ok text-white", now: "bg-primary text-white", error: "bg-danger text-white", todo: "bg-border text-neutral" }[state];
        return (
          <li key={s} aria-current={state === "now" ? "step" : undefined}
            className={`mr-3 flex items-center gap-2.5 text-[14.5px] ${state === "now" ? "font-extrabold" : "font-semibold"} ${state === "todo" ? "text-muted" : "text-text"}`}>
            <span className={`grid h-7 w-7 place-items-center rounded-full text-[13px] font-extrabold ${badge}`}>
              {state === "done" ? "✓" : i + 1}
            </span>
            {s}
            {i < steps.length - 1 && <span className={`ml-0.5 h-0.5 w-7 ${state === "done" ? "bg-ok" : "bg-border-strong"}`} />}
          </li>
        );
      })}
    </ol>
  );
}
