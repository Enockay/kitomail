import { useQueries } from "@tanstack/react-query";
import { domainsApi, type Domain, type DnsRecord } from "@/api/domains";

export const CORE = ["mx", "spf", "dkim", "dmarc"] as const;
export const CORE_LABEL: Record<string, string> = { mx: "MX", spf: "SPF", dkim: "DKIM", dmarc: "DMARC" };

/** Observed status of the four core records per domain, from each domain's DNS table. */
export function useDomainChecks(domains: Domain[] | undefined) {
  const results = useQueries({
    queries: (domains ?? []).map((d) => ({
      queryKey: ["domain", d.id, "dns"],
      queryFn: () => domainsApi.records(d.id),
      staleTime: 60_000,
    })),
  });
  const map: Record<string, Record<string, string>> = {};
  (domains ?? []).forEach((d, i) => {
    const recs = (results[i]?.data ?? []) as DnsRecord[];
    map[d.id] = Object.fromEntries(CORE.map((p) => [p, recs.find((r) => r.purpose === p)?.observed_status ?? "unknown"]));
  });
  return map;
}
