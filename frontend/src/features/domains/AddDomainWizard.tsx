import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { z } from "zod";
import { useUsage } from "@/api/account";
import { errorMessage } from "@/api/client";
import { connectionsApi, domainsApi } from "@/api/domains";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { ProgressSteps } from "@/components/feedback/ProgressSteps";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { domainName } from "@/lib/zod-schemas";

type Method = "spaceship" | "manual";
export const DOMAIN_STEPS = ["Domain", "DNS method", "Review plan", "Apply", "Ready"];

const connSchema = z.object({
  label: z.string().trim().min(1, "Give this connection a name."),
  api_key: z.string().trim().min(8, "Paste the API key."),
  api_secret: z.string().trim().min(8, "Paste the API secret."),
});
type ConnValues = z.infer<typeof connSchema>;

export function AddDomainWizard() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const usage = useUsage().data;
  const [step, setStep] = useState(0);
  const [name, setName] = useState("");
  const [method, setMethod] = useState<Method>("spaceship");
  const [connectionId, setConnectionId] = useState<string | null>(null);

  const nameForm = useForm<{ name: string }>({ resolver: zodResolver(z.object({ name: domainName })) });
  const connForm = useForm<ConnValues>({ resolver: zodResolver(connSchema), defaultValues: { label: "Main Spaceship account" } });
  const connections = useQuery({ queryKey: ["dns-connections"], queryFn: connectionsApi.list, enabled: step === 1 });
  const usable = connections.data?.filter((c) => c.provider === "spaceship") ?? [];
  const [addingKey, setAddingKey] = useState(false);
  const showKeyForm = usable.length === 0 || addingKey;

  const createConn = useMutation({
    mutationFn: async (v: ConnValues) => {
      const c = await connectionsApi.create({ provider: "spaceship", ...v });
      await connectionsApi.test(c.id, name);
      return c;
    },
    onSuccess: (c) => {
      setConnectionId(c.id);
      setAddingKey(false);
      connForm.reset({ label: "Main Spaceship account", api_key: "", api_secret: "" });
      qc.invalidateQueries({ queryKey: ["dns-connections"] });
    },
  });
  const addDomain = useMutation({
    mutationFn: () => domainsApi.add({ name, dns_connection_id: method === "manual" ? null : connectionId }),
    onSuccess: (d) => {
      qc.invalidateQueries({ queryKey: ["domains"] });
      qc.invalidateQueries({ queryKey: ["usage"] });
      navigate(`/domains/${d.id}`);
    },
  });

  return (
    <>
      <PageHeader title="Add a domain" subtitle={name ? <span className="font-mono">{name}</span> :
        usage && `${usage.domains} of ${usage.plan.max_domains} domains used`} />
      <ProgressSteps steps={DOMAIN_STEPS} current={step} />

      {step === 0 && (
        <section className="card max-w-[640px]">
          <form className="flex flex-col gap-4" noValidate
            onSubmit={nameForm.handleSubmit((v) => { setName(v.name.trim().toLowerCase()); setStep(1); })}>
            <Field label="Domain name" placeholder="yourbusiness.co.ke" mono autoFocus {...nameForm.register("name")}
              error={nameForm.formState.errors.name?.message} hint="The part after @ in your email addresses. You must own it." />
            <div className="flex gap-2.5">
              <Button type="submit">Continue</Button>
              <ButtonLink variant="secondary" to="/domains">Cancel</ButtonLink>
            </div>
          </form>
        </section>
      )}

      {step === 1 && (
        <div className="flex max-w-[860px] flex-col gap-[18px]">
          <div className="grid gap-3 sm:grid-cols-2" role="radiogroup" aria-label="DNS method">
            {([["spaceship", "Connect Spaceship", "Recommended. We add the records for you and keep them correct."],
               ["manual", "I will add records myself", "Works with any DNS provider. You copy and paste, we check."]] as const)
              .map(([value, title, body]) => (
                <button key={value} type="button" role="radio" aria-checked={method === value} onClick={() => setMethod(value)}
                  className={`rounded-[14px] border-2 bg-surface p-5 text-left ${method === value ? "border-primary" : "border-border"}`}>
                  <div className="text-base font-extrabold">{title}</div>
                  <div className="mt-1 text-[14.5px] text-muted">{body}</div>
                </button>
              ))}
          </div>

          {method === "spaceship" && (
            <section className="card">
              <h2 className="h2 mb-1">Spaceship API key</h2>
              <p className="mb-4 text-[14.5px] text-muted">
                In Spaceship, open API Manager, create a key with DNS permissions only, and paste it here.
                We store it encrypted and never show it again.
              </p>
              {usable.length > 0 && (
                <fieldset className="mb-4 flex flex-col gap-2">
                  <legend className="mb-1.5 text-[13.5px] font-semibold text-muted">Use a saved connection</legend>
                  {usable.map((c) => (
                    <label key={c.id} className="flex items-center gap-2.5 text-[14.5px] font-semibold">
                      <input type="radio" name="conn" className="h-5 w-5 accent-[var(--primary)]"
                        checked={connectionId === c.id} onChange={() => setConnectionId(c.id)} />
                      {c.label} <span className="font-normal text-muted">({c.status === "ok" ? "working" : c.status})</span>
                    </label>
                  ))}
                </fieldset>
              )}
              {createConn.isSuccess && !showKeyForm && <InlineAlert tone="info">Connection saved and working.</InlineAlert>}
              {!showKeyForm && (
                <button type="button" className="mt-1 text-[14px] font-bold text-primary" onClick={() => setAddingKey(true)}>
                  + Add a different key
                </button>
              )}
              {showKeyForm && (
              <form className="flex flex-col gap-3.5" noValidate onSubmit={connForm.handleSubmit((v) => createConn.mutate(v))}>
                {createConn.isError && <InlineAlert>{errorMessage(createConn.error)}</InlineAlert>}
                <Field label="Name" placeholder="Main Spaceship account" {...connForm.register("label")} error={connForm.formState.errors.label?.message} />
                <div className="grid gap-3.5 sm:grid-cols-2">
                  <Field label="API key" mono autoComplete="off" spellCheck={false} data-1p-ignore data-lpignore="true" data-form-type="other"
                    placeholder="Paste the API key from Spaceship" {...connForm.register("api_key")} error={connForm.formState.errors.api_key?.message} />
                  <Field label="API secret" type="password" mono autoComplete="new-password" spellCheck={false} data-1p-ignore data-lpignore="true" data-form-type="other"
                    placeholder="Paste the API secret" {...connForm.register("api_secret")}
                    error={connForm.formState.errors.api_secret?.message} />
                </div>
                <div><Button type="submit" variant="secondary" loading={createConn.isPending}>Save connection</Button></div>
              </form>
              )}
            </section>
          )}

          {addDomain.isError && <InlineAlert>{errorMessage(addDomain.error)}</InlineAlert>}
          <div className="flex flex-wrap gap-2.5">
            <Button variant="secondary" onClick={() => setStep(0)}>Back</Button>
            <Button loading={addDomain.isPending} disabled={method === "spaceship" && !connectionId} onClick={() => addDomain.mutate()}>
              {method === "spaceship" ? "Build the DNS plan" : "Show me the records"}
            </Button>
          </div>
        </div>
      )}
    </>
  );
}
