import React from "react";
import { useQuery } from "@tanstack/react-query";
import { apiRequest } from "../../api/client";

interface AuditLogEntry {
  id: string;
  occurred_at: string;
  actor_user_id: string | null;
  actor_roles: string[];
  action: string;
  entity_type: string;
  entity_id: string;
  ip_address: string;
}

interface AIUsageSummary {
  total_requests: number;
  failed_requests: number;
  total_prompt_tokens: number;
  total_completion_tokens: number;
  total_estimated_cost_usd: number;
  avg_latency_ms: number;
}

export const AuditMonitoringPage: React.FC = () => {
  const auditQuery = useQuery({
    queryKey: ["audit-logs"],
    queryFn: () => apiRequest<{ items: AuditLogEntry[]; total: number }>("/audit-logs?page_size=25"),
  });

  const usageQuery = useQuery({
    queryKey: ["ai-usage-summary"],
    queryFn: () => apiRequest<AIUsageSummary>("/ai-usage/summary"),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Audit Logs & AI Usage Monitoring (Module 18)</h1>
        <p className="text-sm text-slate-600">
          Append-only governance trail and real-time LLM token/cost telemetry.
        </p>
      </div>

      {/* AI Telemetry KPIs */}
      {usageQuery.data && (
        <div className="grid gap-4 md:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Total AI Requests</div>
            <div className="mt-1 text-2xl font-bold text-slate-900">
              {usageQuery.data.total_requests}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Total Tokens (In + Out)</div>
            <div className="mt-1 text-2xl font-bold text-slate-900">
              {(
                usageQuery.data.total_prompt_tokens + usageQuery.data.total_completion_tokens
              ).toLocaleString()}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Estimated Cost (USD)</div>
            <div className="mt-1 text-2xl font-bold text-indigo-600">
              ${usageQuery.data.total_estimated_cost_usd.toFixed(4)}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Avg Latency</div>
            <div className="mt-1 text-2xl font-bold text-slate-900">
              {usageQuery.data.avg_latency_ms} ms
            </div>
          </div>
        </div>
      )}

      {/* Audit Log Table */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Timestamp</th>
              <th className="px-4 py-3">Action</th>
              <th className="px-4 py-3">Entity</th>
              <th className="px-4 py-3">Actor Roles</th>
              <th className="px-4 py-3">IP</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {auditQuery.data?.items.map((row) => (
              <tr key={row.id}>
                <td className="px-4 py-3 text-xs text-slate-500">
                  {new Date(row.occurred_at).toLocaleString()}
                </td>
                <td className="px-4 py-3 font-mono text-xs font-semibold text-slate-800">
                  {row.action}
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">
                  {row.entity_type} · {row.entity_id}
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">
                  {row.actor_roles.join(", ") || "system"}
                </td>
                <td className="px-4 py-3 font-mono text-xs text-slate-500">{row.ip_address}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
