import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { errorMessage } from "@/api/client";
import { domainsApi, type Plan } from "@/api/domains";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { TONE_CLASSES, type Tone } from "@/components/feedback/StatusChip";
import { Button } from "@/components/ui/Button";
import { MobileItem, MobileList } from "@/components/ui/MobileList";

type Item = { action: string; type: string; host: string; before: string | null; after: string | null;
  reason: string; destructive: boolean };

const ACTION: Record<string, [Tone, string]> = {
  create: ["ok", "Create"], update: ["info", "Update"], delete: ["danger", "Delete"], conflict: ["danger", "Conflict"],
};

/** The design's "Review these DNS changes" screen: plan table, a warning for destructive items, and a summary. */
export function ChangePlanReview({ domainId, domainName, plan, providerName }:
  { domainId: string; domainName: string; plan: Plan; providerName: string }) {
  const qc = useQueryClient();
  const [confirmed, setConfirmed] = useState(false);
  const items = plan.items as unknown as Item[];
  const count = (a: string) => items.filter((i) => i.action === a).length;
  const approve = useMutation({
    mutationFn: () => domainsApi.approvePlan(domainId, plan.id, confirmed),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["domain", domainId] }),
  });
  const blocked = plan.has_conflicts || (plan.has_destructive && !confirmed);
  const changes = items.filter((i) => i.action !== "conflict").length;

  return (
    <div className="flex flex-wrap items-start gap-[18px]">
      <div className="flex min-w-0 flex-[1_1_640px] flex-col gap-[18px]">
        <section className="card">
          <h2 className="h2 mb-0.5">Review these DNS changes</h2>
          <div className="mb-2.5 text-[14.5px] text-muted">
            Nothing is written to {providerName} until you press Apply. Records for your website are left alone.
          </div>
          <MobileList>
            {items.map((it, i) => {
              const [tone, label] = ACTION[it.action] ?? ["neutral", it.action];
              return (
                <MobileItem key={i}>
                  <div className="flex items-center gap-2">
                    <span className={`inline-block rounded-full px-[11px] py-0.5 text-[12.5px] font-extrabold ${TONE_CLASSES[tone]}`}>{label}</span>
                    <span className="font-mono text-[13px] font-medium">{it.type} {it.host}</span>
                  </div>
                  <div className="text-[13.5px] text-muted">{it.reason}</div>
                  {it.action === "update" && it.before && <div className="break-all font-mono text-[12.5px] text-muted line-through">{it.before}</div>}
                  <div className={`break-all font-mono text-[12.5px] ${it.action === "delete" ? "text-muted" : ""}`}>{it.action === "delete" ? it.before : it.after}</div>
                </MobileItem>
              );
            })}
          </MobileList>
          <div className="hidden overflow-x-auto sm:block">
            <table className="data-table min-w-[640px] !text-sm">
              <thead><tr><th>Change</th><th>Record</th><th>Value</th></tr></thead>
              <tbody>
                {items.map((it, i) => {
                  const [tone, label] = ACTION[it.action] ?? ["neutral", it.action];
                  const value = it.action === "delete" ? it.before : it.after;
                  return (
                    <tr key={i} className="align-top">
                      <td className="whitespace-nowrap py-[13px] pr-3.5">
                        <span className={`inline-block rounded-full px-[11px] py-0.5 text-[12.5px] font-extrabold ${TONE_CLASSES[tone]}`}>{label}</span>
                      </td>
                      <td className="py-[13px] pr-3.5">
                        <div className="font-mono text-[13px] font-medium">{it.type} {it.host}</div>
                        <div className="mt-0.5 text-[13px] text-muted">{it.reason}</div>
                      </td>
                      <td className={`max-w-[330px] break-all py-[13px] font-mono text-[12.5px] ${it.action === "delete" ? "text-muted" : ""}`}>
                        {it.action === "update" && it.before && <div className="text-muted line-through">{it.before}</div>}
                        {value}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        {plan.has_conflicts && (
          <InlineAlert title="Some records conflict">
            Fix the records marked Conflict at {providerName}, then rebuild the plan.
          </InlineAlert>
        )}
        {plan.has_destructive && !plan.has_conflicts && (
          <section className="rounded-[14px] border border-[#F3D9A0] bg-[#FFF7E6] px-[22px] py-[18px]">
            <div className="mb-1 text-base font-extrabold">{count("delete") === 1 ? "One change moves your mail" : "Some changes move your mail"}</div>
            <div className="mb-3 text-[14.5px] text-[#5C4400]">
              Deleting the old MX record sends new mail for {domainName} to KitoMail instead of the previous host.
              Mail already stored at the old host is not moved.
            </div>
            <label className="flex items-center gap-2.5 text-[14.5px] font-semibold">
              <input type="checkbox" checked={confirmed} onChange={(e) => setConfirmed(e.target.checked)} className="h-5 w-5 accent-[var(--primary)]" />
              I understand, and I have copied any mail I still need.
            </label>
          </section>
        )}
      </div>

      <aside className="card flex w-full min-w-0 flex-col gap-3.5 lg:max-w-[360px] lg:flex-[1_1_280px]">
        <h2 className="h2">Summary</h2>
        <div className="grid grid-cols-2 gap-2.5">
          {([["create", "To create", "ok"], ["update", "To update", "info"], ["delete", "To delete", "danger"], ["conflict", "Conflicts", "neutral"]] as const)
            .map(([a, label, tone]) => (
              <div key={a} className={`rounded-[10px] p-3 ${TONE_CLASSES[tone]}`}>
                <div className="text-2xl font-extrabold leading-tight">{count(a)}</div>
                <div className="text-[13px] font-semibold">{label}</div>
              </div>
            ))}
        </div>
        <div className="border-t border-border pt-3.5 text-sm text-muted">
          <div className="mb-1 font-bold text-text">What happens next</div>
          We write the records to {providerName}, then check DNS every few minutes. Most domains are ready in under
          15 minutes, and we keep checking for 48 hours.
        </div>
        {approve.isError && <InlineAlert>{errorMessage(approve.error)}</InlineAlert>}
        <Button className="w-full !min-h-[48px] !text-[15px]" loading={approve.isPending} disabled={blocked} onClick={() => approve.mutate()}>
          Apply {changes} {changes === 1 ? "change" : "changes"}
        </Button>
      </aside>
    </div>
  );
}
