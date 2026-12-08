import { Tag } from "@/components/feedback/StatusChip";
import { CORE, CORE_LABEL } from "./useDomainChecks";

export function CheckTags({ checks }: { checks: Record<string, string> | undefined }) {
  return (
    <span className="inline-flex gap-1.5">
      {CORE.map((p) => {
        const s = checks?.[p] ?? "unknown";
        return (
          <Tag key={p} tone={s === "ok" ? "ok" : s === "unknown" ? "neutral" : "danger"}>
            <span title={`${CORE_LABEL[p]}: ${s}`}>{CORE_LABEL[p]}</span>
          </Tag>
        );
      })}
    </span>
  );
}
