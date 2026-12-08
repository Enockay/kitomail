import { useQuery } from "@tanstack/react-query";
import axios from "axios";
import { StatusChip } from "@/components/feedback/StatusChip";

export function DashboardPage() {
  const health = useQuery({
    queryKey: ["ready"],
    queryFn: () => axios.get("/api/ready").then((r) => r.data.status as string),
    retry: false,
  });
  return (
    <div className="space-y-4">
      <h1 className="text-2xl font-semibold">Dashboard</h1>
      <div className="rounded-lg border border-border bg-surface p-4">
        <div className="text-sm text-muted">API</div>
        <div className="mt-1">
          {health.isLoading ? "Checking…" : <StatusChip status={health.isSuccess ? "healthy" : "broken"} />}
        </div>
      </div>
    </div>
  );
}
