import { zodResolver } from "@hookform/resolvers/zod";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { useForm } from "react-hook-form";
import { useNavigate } from "react-router-dom";
import { z } from "zod";
import { useUsage } from "@/api/account";
import { errorMessage } from "@/api/client";
import { connectionsApi, domainsApi, providersApi, type DnsProviderInfo } from "@/api/domains";
import { InlineAlert } from "@/components/feedback/InlineAlert";
import { ProgressSteps } from "@/components/feedback/ProgressSteps";
import { PageHeader } from "@/components/layout/PageHeader";
import { Button, ButtonLink } from "@/components/ui/Button";
import { Field } from "@/components/ui/Field";
import { domainName } from "@/lib/zod-schemas";

export const DOMAIN_STEPS = ["Domain", "DNS method", "Review plan", "Apply", "Ready"];

const MANUAL = "manual";

export function AddDomainWizard() {
  const navigate = useNavigate();
  const qc = useQueryClient();
  const usage = useUsage().data;
  const [step, setStep] = useState(0);
  const [name, setName] = useState("");
  const [method, setMethod] = useState<string | null>(null);
  const [connectionId, setConnectionId] = useState<string | null>(null);

  const nameForm = useForm<{ name: string }>({ resolver: zodResolver(z.object({ name: domainName })) });
  const providers = useQuery({ queryKey: ["dns-providers"], queryFn: providersApi.list, staleTime: Infinity });
  const detected = useQuery({ queryKey: ["dns-detect", name], queryFn: () => providersApi.detect(name),
    enabled: step === 1 && !!name, staleTime: 60_000 });
  const connections = useQuery({ queryKey: ["dns-connections"], queryFn: connectionsApi.list, enabled: step === 1 });

  // Preselect what the nameservers point at; fall back to the first provider.
  useEffect(() => {
    if (step !== 1 || method !== null || !providers.data || detected.isLoading) return;
    setMethod(detected.data?.provider ?? providers.data[0]?.code ?? MANUAL);
  }, [step, method, providers.data, detected.isLoading, detected.data]);

  const provider = providers.data?.find((p) => p.code === method);
  const usable = connections.data?.filter((c) => c.provider === method && c.status !== "revoked") ?? [];

  const addDomain = useMutation({
    mutationFn: () => domainsApi.add({ name, dns_connection_id: method === MANUAL ? null : connectionId }),
    onSuccess: (d) => {
      qc.invalidateQueries({ queryKey: ["domains"] });
      qc.invalidateQueries({ queryKey: ["usage"] });
      navigate(`/domains/${d.id}`);
    },
  });

  const choices: [string, string, string][] = [
    ...(providers.data ?? []).map((p): [string, string, string] => [p.code, `Connect ${p.name}`, p.summary]),
    [MANUAL, "I will add records myself", "Works with any DNS provider. You copy and paste, we check."],
  ];

  return (
    <>
      <PageHeader title="Add a domain" subtitle={name ? <span className="font-mono">{name}</span> :
        usage && `${usage.domains} of ${usage.plan.max_domains} domains used`} />
      <ProgressSteps steps={DOMAIN_STEPS} current={step} />

      {step === 0 && (
        <section className="card max-w-[640px]">
          <form className="flex flex-col gap-4" noValidate
            onSubmit={nameForm.handleSubmit((v) => {
              setName(v.name.trim().toLowerCase()); setMethod(null); setConnectionId(null); setStep(1);
            })}>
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
          <DetectedNote nameservers={detected.data?.nameservers} provider={providers.data?.find((p) => p.code === detected.data?.provider)}
            loading={detected.isLoading} />
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" role="radiogroup" aria-label="DNS method">
            {choices.map(([value, title, text]) => (
              <button key={value} type="button" role="radio" aria-checked={method === value}
                onClick={() => { setMethod(value); setConnectionId(null); }}
                className={`rounded-[14px] border-2 bg-surface p-5 text-left ${method === value ? "border-primary" : "border-border"}`}>
                <div className="flex items-center gap-2 text-base font-extrabold">
                  {title}
                  {value === detected.data?.provider && <span className="rounded-full bg-primary/10 px-2 py-0.5 text-[11.5px] font-bold text-primary">Your DNS</span>}
                </div>
                <div className="mt-1 text-[14.5px] text-muted">{text}</div>
              </button>
            ))}
          </div>

          {provider && (
            <ProviderCard key={provider.code} provider={provider} domain={name} saved={usable}
              connectionId={connectionId} onConnected={setConnectionId} />
          )}

          {addDomain.isError && <InlineAlert>{errorMessage(addDomain.error)}</InlineAlert>}
          <div className="flex flex-wrap gap-2.5">
            <Button variant="secondary" onClick={() => setStep(0)}>Back</Button>
            <Button loading={addDomain.isPending} disabled={!method || (method !== MANUAL && !connectionId)}
              onClick={() => addDomain.mutate()}>
              {method === MANUAL ? "Show me the records" : "Build the DNS plan"}
            </Button>
          </div>
        </div>
      )}
    </>
  );
}

function DetectedNote({ nameservers, provider, loading }:
  { nameservers?: string[]; provider?: DnsProviderInfo; loading: boolean }) {
  if (loading) return <p className="text-[14px] text-muted">Checking where this domain's DNS is hosted…</p>;
  if (!nameservers?.length) return null;
  return (
    <p className="text-[14px] text-muted">
      Nameservers: <span className="font-mono text-ink">{nameservers.join(", ")}</span>
      {provider ? <> — that looks like <b className="text-ink">{provider.name}</b>.</>
        : <> — not a provider we connect to yet, so adding the records yourself is the way.</>}
    </p>
  );
}

function ProviderCard({ provider, domain, saved, connectionId, onConnected }: {
  provider: DnsProviderInfo; domain: string; saved: { id: string; label: string; status: string }[];
  connectionId: string | null; onConnected: (id: string) => void;
}) {
  const qc = useQueryClient();
  const blank = () => Object.fromEntries(provider.fields.map((f) => [f.key, ""]));
  const [label, setLabel] = useState(`My ${provider.name} account`);
  const [values, setValues] = useState<Record<string, string>>(blank);
  const [missing, setMissing] = useState<string[]>([]);
  const [adding, setAdding] = useState(false);
  const showForm = saved.length === 0 || adding;

  const create = useMutation({
    mutationFn: async () => {
      const c = await connectionsApi.create({ provider: provider.code, label: label.trim(), credentials: values });
      await connectionsApi.test(c.id, domain);
      return c;
    },
    onSuccess: (c) => {
      onConnected(c.id);
      setAdding(false);
      setValues(blank());
      qc.invalidateQueries({ queryKey: ["dns-connections"] });
    },
    onError: () => qc.invalidateQueries({ queryKey: ["dns-connections"] }),
  });

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    const empty = provider.fields.filter((f) => !values[f.key]?.trim()).map((f) => f.key);
    setMissing(empty);
    if (empty.length === 0 && label.trim()) create.mutate();
  };

  return (
    <section className="card">
      <h2 className="h2 mb-1">Connect {provider.name}</h2>
      <ol className="mb-4 list-decimal space-y-1 pl-5 text-[14.5px] text-muted">
        {provider.steps.map((s) => <li key={s}>{s}</li>)}
      </ol>
      <p className="mb-4 text-[13.5px] text-muted">We store these encrypted and never show them again.
        {provider.docs_url && <> <a className="font-semibold text-primary" href={provider.docs_url} target="_blank" rel="noreferrer">Help</a></>}
      </p>

      {saved.length > 0 && (
        <fieldset className="mb-4 flex flex-col gap-2">
          <legend className="mb-1.5 text-[13.5px] font-semibold text-muted">Use a saved connection</legend>
          {saved.map((c) => (
            <label key={c.id} className="flex items-center gap-2.5 text-[14.5px] font-semibold">
              <input type="radio" name="conn" className="h-5 w-5 accent-[var(--primary)]"
                checked={connectionId === c.id} onChange={() => onConnected(c.id)} />
              {c.label} <span className="font-normal text-muted">({c.status === "ok" ? "working" : c.status})</span>
            </label>
          ))}
        </fieldset>
      )}
      {create.isSuccess && !showForm && <InlineAlert tone="info">Connection saved and working.</InlineAlert>}
      {!showForm && (
        <button type="button" className="mt-1 text-[14px] font-bold text-primary" onClick={() => setAdding(true)}>
          + Add a different {provider.name} account
        </button>
      )}
      {showForm && (
        <form className="flex flex-col gap-3.5" noValidate onSubmit={submit}>
          {create.isError && <InlineAlert>{errorMessage(create.error)}</InlineAlert>}
          <Field label="Name" value={label} onChange={(e) => setLabel(e.target.value)}
            error={label.trim() ? undefined : "Give this connection a name."} />
          <div className="grid gap-3.5 sm:grid-cols-2">
            {provider.fields.map((f) => (
              <Field key={f.key} label={f.label} mono placeholder={f.placeholder} hint={f.help ?? undefined}
                type={f.secret ? "password" : "text"} autoComplete={f.secret ? "new-password" : "off"} spellCheck={false}
                data-1p-ignore data-lpignore="true" data-form-type="other"
                value={values[f.key] ?? ""} onChange={(e) => setValues((v) => ({ ...v, [f.key]: e.target.value }))}
                error={missing.includes(f.key) ? `Enter the ${/^.[A-Z]/.test(f.label) ? f.label : f.label[0].toLowerCase() + f.label.slice(1)}.` : undefined} />
            ))}
          </div>
          <div><Button type="submit" variant="secondary" loading={create.isPending}>Save and test connection</Button></div>
        </form>
      )}
    </section>
  );
}
