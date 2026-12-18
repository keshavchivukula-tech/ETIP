import React from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, ShieldAlert } from "lucide-react";
import { apiRequest } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";

interface MatchRow {
  id: string;
  req_code: string;
  requirement_title: string;
  is_mandatory: boolean;
  match_level: string;
  primary_knowledge_item_id: string | null;
  cited_knowledge_item_ids: string[];
  rationale: string;
  gap_description: string;
  grounding_warnings: string[];
  verification_status: string;
}

export const CapabilityMatchTab: React.FC<{ tenderId: string }> = ({ tenderId }) => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const canRun = hasRole("ADMIN", "TENDER_MANAGER", "TECH_REVIEWER");
  const canVerify = hasRole("ADMIN", "TENDER_MANAGER", "TECH_REVIEWER", "DELIVERY_PM");

  const matchesQuery = useQuery({
    queryKey: ["capability-matches", tenderId],
    queryFn: () => apiRequest<MatchRow[]>(`/tenders/${tenderId}/capability-matches`),
  });

  const runMatch = useMutation({
    mutationFn: () =>
      apiRequest(`/tenders/${tenderId}/capability-matches/run`, { method: "POST" }),
  });

  const verifyMatch = useMutation({
    mutationFn: (matchId: string) =>
      apiRequest(`/tenders/${tenderId}/capability-matches/${matchId}`, {
        method: "PATCH",
        body: JSON.stringify({ verification_status: "VERIFIED" }),
      }),
    onSuccess: () =>
      void queryClient.invalidateQueries({ queryKey: ["capability-matches", tenderId] }),
  });

  const rows = matchesQuery.data ?? [];
  const fullCount = rows.filter((r) => r.match_level === "FULL").length;
  const partialCount = rows.filter((r) => r.match_level === "PARTIAL").length;
  const gapCount = rows.filter((r) => r.match_level === "MISSING_EVIDENCE").length;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2 text-xs font-semibold">
          <span className="rounded-full bg-emerald-50 px-3 py-1 text-emerald-700">
            Full Match: {fullCount}
          </span>
          <span className="rounded-full bg-amber-50 px-3 py-1 text-amber-700">
            Partial: {partialCount}
          </span>
          <span className="rounded-full bg-red-50 px-3 py-1 text-red-700">
            Missing Evidence: {gapCount}
          </span>
        </div>

        {canRun && (
          <button
            onClick={() => runMatch.mutate()}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Play className="h-3.5 w-3.5" />
            Run Grounded Capability Match
          </button>
        )}
      </div>

      <div className="space-y-3">
        {rows.map((m) => (
          <div key={m.id} className="rounded-xl border border-slate-200 bg-white p-4 space-y-2">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="text-sm font-semibold text-slate-900">
                <span className="font-mono text-indigo-700">{m.req_code}</span> ·{" "}
                {m.requirement_title}
              </div>
              <div className="flex items-center gap-2">
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                    m.match_level === "FULL"
                      ? "bg-emerald-50 text-emerald-700"
                      : m.match_level === "PARTIAL"
                      ? "bg-amber-50 text-amber-700"
                      : "bg-red-50 text-red-700"
                  }`}
                >
                  {m.match_level}
                </span>
                <span className="rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
                  {m.verification_status}
                </span>
              </div>
            </div>

            <p className="text-xs text-slate-700">{m.rationale}</p>

            {m.gap_description && (
              <div className="rounded bg-red-50 px-3 py-1.5 text-xs text-red-800">
                Gap / Clarification: {m.gap_description}
              </div>
            )}

            {m.grounding_warnings.length > 0 && (
              <div className="flex items-center gap-1.5 text-xs text-amber-700">
                <ShieldAlert className="h-3.5 w-3.5" />
                {m.grounding_warnings.join(" | ")}
              </div>
            )}

            <div className="flex items-center justify-between pt-1 text-xs text-slate-500">
              <span>Cited Knowledge Items: {m.cited_knowledge_item_ids.length}</span>
              {canVerify && m.verification_status !== "VERIFIED" && (
                <button
                  onClick={() => verifyMatch.mutate(m.id)}
                  className="rounded border border-emerald-200 px-2.5 py-1 text-xs font-medium text-emerald-700 hover:bg-emerald-50"
                >
                  Verify Match
                </button>
              )}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
