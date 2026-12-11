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

  // Preselect what the nameservers point at. Nameservers we cannot connect to mean adding records by hand.
  useEffect(() => {
    if (step !== 1 || method !== null || !providers.data || detected.isLoading) return;
    const ns = detected.data?.nameservers ?? [];
    setMethod(detected.data?.provider ?? (ns.length ? MANUAL : providers.data[0]?.code ?? MANUAL));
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

  const choices: [string, string, string, string][] = [
    ...(providers.data ?? []).map((p): [string, string, string, string] => [p.code, `Connect ${p.name}`, p.who, p.summary]),
    [MANUAL, "I will add records myself", "Your domain is anywhere else (GoDaddy, Namecheap, Cloudflare, a local registrar), or you are not sure.",
      "Works with every provider. We show each record to copy, and check it for you."],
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
          <WhichOne nameservers={detected.data?.nameservers} loading={detected.isLoading} dnsHost={detected.data?.dns_host ?? null}
            provider={providers.data?.find((p) => p.code === detected.data?.provider)} />
          <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3" role="radiogroup" aria-label="DNS method">
            {choices.map(([value, title, who, text]) => (
              <button key={value} type="button" role="radio" aria-checked={method === value}
                onClick={() => { setMethod(value); setConnectionId(null); }}
                className={`rounded-[14px] border-2 bg-surface p-5 text-left ${method === value ? "border-primary" : "border-border"}`}>
                <div className="flex items-center gap-2 text-base font-extrabold">
                  {title}
                  {value === detected.data?.provider && <span className="rounded-full bg-primary/10 px-2 py-0.5 text-[11.5px] font-bold text-primary">Your DNS</span>}
                </div>
                <div className="mt-2 text-[13.5px] font-semibold text-text">Choose this if: <span className="font-normal">{who}</span></div>
                <div className="mt-1 text-[13.5px] text-muted">{text}</div>
              </button>
            ))}
          </div>

          {method === MANUAL && (
            <section className="card">
              <h2 className="h2 mb-2">What happens next</h2>
              <ol className="list-decimal space-y-1.5 pl-5 text-[14.5px] text-muted">
                <li>We show you a short list of records (MX, TXT and a few others) with a <b className="text-text">Copy</b> button for each.</li>
                <li>Sign in {detected.data?.dns_host ? <>at <b className="text-text">{detected.data.dns_host}</b></> : "where your domain's DNS is managed"}{" "}
                  and add each record in its DNS settings, exactly as shown.</li>
                <li>We check your domain every few minutes and tell you when each record is right. Mail starts working when all are green.</li>
              </ol>
              <p className="mt-3 text-[13.5px] text-muted">Changes usually show within an hour, sometimes up to a day.</p>
            </section>
          )}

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
            {method && method !== MANUAL && !connectionId && (
              <span className="self-center text-[13.5px] text-muted">Save and test the connection above first.</span>
            )}
          </div>
        </div>
      )}
    </>
  );
}

/** ns1.truehost.co.ke -> truehost.co.ke: the company behind a nameserver, for plain-language hints. */
function company(ns: string): string {
  const parts = ns.split(".");
  const take = parts.length > 2 && ["co", "or", "ac", "go", "ne", "com", "net", "org"].includes(parts[parts.length - 2]) ? 3 : 2;
  return parts.slice(-take).join(".");
}

function WhichOne({ nameservers, provider, loading, dnsHost }:
  { nameservers?: string[]; provider?: DnsProviderInfo; loading: boolean; dnsHost: string | null }) {
  const ns = nameservers ?? [];
  const where = dnsHost ?? [...new Set(ns.map(company))].join(", ");
  return (
    <section className="rounded-[14px] border border-primary/30 bg-primary-soft px-5 py-4 text-[14.5px]">
      <div className="font-extrabold text-primary-ink">Which option should I choose?</div>
      <p className="mt-1 text-text">
        Choose the company where your domain's DNS is managed. That is where its nameservers point: usually where you
        bought the domain, or your web hosting company if you moved it there.
      </p>
      <p className="mt-2 text-text">
        {loading ? "Checking where this domain's DNS is managed…"
          : provider ? <>We checked: this domain's DNS is at <b>{where}</b>, so choose <b>Connect {provider.name}</b>. We selected it for you.</>
          : ns.length ? <>We checked: this domain's DNS is at <b>{where}</b>. We cannot connect to that company automatically yet, so
              choose <b>I will add records myself</b>. We selected it for you.</>
          : <>We could not see any nameservers for this domain. If you only just bought it, wait a few minutes and come back. Otherwise
              pick the company where you manage it, or add the records yourself.</>}
      </p>
      {ns.length > 0 && <p className="mt-1.5 text-[13px] text-muted">Nameservers: <span className="font-mono">{ns.join(", ")}</span></p>}
    </section>
  );
}

/** Steps use **text** for the names of buttons and menus. */
function Rich({ text }: { text: string }) {
  return <>{text.split("**").map((part, i) => (i % 2 ? <b key={i} className="text-text">{part}</b> : part))}</>;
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
      <p className="mb-3 text-[14.5px] text-muted">Do this once. After that we add and fix your mail records for you.</p>
      <ol className="mb-4 flex list-none flex-col gap-2.5 p-0">
        {provider.steps.map((s, i) => (
          <li key={s} className="flex gap-3 text-[14.5px] text-muted">
            <span className="grid h-6 w-6 flex-none place-items-center rounded-full bg-primary text-[12.5px] font-bold text-white">{i + 1}</span>
            <span className="pt-0.5"><Rich text={s} /></span>
          </li>
        ))}
      </ol>
      {provider.note && (
        <p className="mb-4 rounded-xl bg-bg px-4 py-3 text-[14px] text-text">{provider.note}</p>
      )}
      <p className="mb-4 text-[13.5px] text-muted">We store these encrypted and never show them again.
        {provider.docs_url && <> <a className="font-semibold text-primary" href={provider.docs_url} target="_blank" rel="noreferrer">{provider.name} help</a></>}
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
