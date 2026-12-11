import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { z } from "zod";
import { errorMessage } from "@/api/client";
import { domainsApi } from "@/api/domains";
import { mailboxesApi, type MailboxCreated } from "@/api/mailboxes";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { Button } from "@/components/ui/Button";
import { CopyField } from "@/components/ui/CopyField";
import { Dialog } from "@/components/ui/Dialog";
import { Field } from "@/components/ui/Field";
import { localPart } from "@/lib/zod-schemas";

const schema = z.object({
  domain_id: z.string().min(1, "Choose a domain."),
  local_part: localPart,
  display_name: z.string().trim().max(120).optional(),
  password: z.string().optional(),
  welcome_copy_to: z.union([z.literal(""), z.string().trim().email("Type a full email address, like jane@gmail.com.")]).optional(),
});
type Values = z.infer<typeof schema>;

export function CreateMailboxDialog({ open, onClose, defaultDomainId }:
  { open: boolean; onClose: () => void; defaultDomainId?: string }) {
  const qc = useQueryClient();
  const navigate = useNavigate();
  const [created, setCreated] = useState<MailboxCreated | null>(null);
  const domains = useQuery({ queryKey: ["domains"], queryFn: domainsApi.list, enabled: open });
  const usable = domains.data?.filter((d) => d.status === "active" || d.status === "degraded") ?? [];
  const { register, handleSubmit, watch, reset, formState: { errors } } = useForm<Values>({
    resolver: zodResolver(schema), values: { domain_id: defaultDomainId ?? usable[0]?.id ?? "", local_part: "" },
  });
  const domainName = usable.find((d) => d.id === watch("domain_id"))?.name ?? "";

  const create = useMutation({
    mutationFn: (v: Values) => mailboxesApi.create({ domain_id: v.domain_id, local_part: v.local_part,
      display_name: v.display_name || null, password: v.password || null,
      welcome_copy_to: v.welcome_copy_to || null }),
    onSuccess: (mb) => {
      qc.invalidateQueries({ queryKey: ["mailboxes"] });
      if (mb.generated_password) setCreated(mb);
      else finish(mb.id);
    },
  });

  function finish(id?: string) {
    setCreated(null);
    reset();
    create.reset();
    onClose();
    if (id) navigate(`/mailboxes/${id}`);
  }

  return (
    <Dialog open={open} onClose={() => finish(created?.id)} title={created ? "Mailbox created" : "Create a mailbox"}>
      {created ? (
        <div className="space-y-4">
          <InlineAlert tone="warn" title="Save this password now">
            It is shown only once. Give it to the person who will use {created.address}. A welcome email with
            directions is on its way to the new mailbox.
          </InlineAlert>
          <CopyField label="Address" value={created.address} />
          <CopyField label="Password" value={created.generated_password ?? ""} />
          <Button onClick={() => finish(created.id)}>I saved it</Button>
        </div>
      ) : usable.length === 0 && !domains.isLoading ? (
        <InlineAlert tone="info">Add a domain and finish its DNS setup before creating mailboxes.</InlineAlert>
      ) : (
        <form className="space-y-4" noValidate onSubmit={handleSubmit((v) => create.mutate(v))}>
          {create.isError && <InlineAlert>{errorMessage(create.error)}</InlineAlert>}
          <label className="block space-y-1">
            <span className="text-sm font-medium">Domain</span>
            <select {...register("domain_id")} className="w-full rounded-md border border-border bg-bg px-3 py-2 font-mono text-sm">
              {usable.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
          </label>
          <div className="flex items-end gap-2">
            <div className="flex-1">
              <Field label="Address" mono placeholder="jane" {...register("local_part")} error={errors.local_part?.message} />
            </div>
            <span className="pb-2 font-mono text-sm text-muted">@{domainName}</span>
          </div>
          <Field label="Display name" placeholder="Jane Wanjiku" {...register("display_name")} hint="Optional" />
          <Field label="Password" type="password" autoComplete="new-password" {...register("password")}
            hint="Leave empty and we generate a strong one, shown once." />
          <Field label="Also send the welcome email to" type="email" placeholder="jane@gmail.com"
            {...register("welcome_copy_to")} error={errors.welcome_copy_to?.message}
            hint="Optional. A welcome with directions always arrives in the new mailbox; add the person's own address so they get it before they sign in. The password is never included." />
          <div className="flex justify-end gap-2">
            <Button type="button" variant="secondary" onClick={() => finish()}>Cancel</Button>
            <Button type="submit" loading={create.isPending}>Create</Button>
          </div>
        </form>
      )}
    </Dialog>
  );
}
