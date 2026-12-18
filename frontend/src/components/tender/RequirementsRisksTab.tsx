import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, CheckCircle2, Play, Plus } from "lucide-react";
import { apiRequest } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";

interface RequirementItem {
  id: string;
  req_code: string;
  category: string;
  is_mandatory: boolean;
  title: string;
  description: string;
  source_document_id: string | null;
  source_page_number: number | null;
  source_clause_ref: string;
  verification_status: string;
  eligibility_status: string;
  needs_revalidation: boolean;
}

interface RiskItem {
  id: string;
  category: string;
  title: string;
  severity: string;
  likelihood: string;
  source_page_number: number | null;
  mitigation_plan: string;
  verification_status: string;
}

interface BriefItem {
  executive_summary: string;
  scope_summary: string;
  evaluation_criteria: string;
  verification_status: string;
}

export const RequirementsRisksTab: React.FC<{ tenderId: string }> = ({ tenderId }) => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const canTriggerAI = hasRole("ADMIN", "TENDER_MANAGER", "TECH_REVIEWER");
  const canVerify = hasRole(
    "ADMIN",
    "TENDER_MANAGER",
    "TECH_REVIEWER",
    "DELIVERY_PM",
    "COMMERCIAL_REVIEWER"
  );

  const [newTitle, setNewTitle] = useState("");
  const [newCategory, setNewCategory] = useState("TECHNICAL");
  const [newMandatory, setNewMandatory] = useState(false);

  const reqsQuery = useQuery({
    queryKey: ["requirements", tenderId],
    queryFn: () => apiRequest<RequirementItem[]>(`/tenders/${tenderId}/requirements`),
  });

  const risksQuery = useQuery({
    queryKey: ["risks", tenderId],
    queryFn: () => apiRequest<RiskItem[]>(`/tenders/${tenderId}/risks`),
  });

  const briefQuery = useQuery({
    queryKey: ["brief", tenderId],
    queryFn: () => apiRequest<BriefItem | null>(`/tenders/${tenderId}/brief`),
  });

  const runExtract = useMutation({
    mutationFn: () =>
      apiRequest(`/tenders/${tenderId}/requirements/extract`, { method: "POST" }),
  });

  const runBriefRisks = useMutation({
    mutationFn: () =>
      apiRequest(`/tenders/${tenderId}/analysis/generate`, { method: "POST" }),
  });

  const addReq = useMutation({
    mutationFn: () =>
      apiRequest(`/tenders/${tenderId}/requirements`, {
        method: "POST",
        body: JSON.stringify({
          title: newTitle,
          category: newCategory,
          is_mandatory: newMandatory,
        }),
      }),
    onSuccess: () => {
      setNewTitle("");
      void queryClient.invalidateQueries({ queryKey: ["requirements", tenderId] });
    },
  });

  const patchReq = useMutation({
    mutationFn: ({ id, body }: { id: string; body: Record<string, unknown> }) =>
      apiRequest(`/tenders/${tenderId}/requirements/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["requirements", tenderId] }),
  });

  return (
    <div className="space-y-6">
      {/* Action Bar */}
      {canTriggerAI && (
        <div className="flex flex-wrap gap-3">
          <button
            onClick={() => runExtract.mutate()}
            className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Play className="h-3.5 w-3.5" />
            AI Extract Requirements
          </button>
          <button
            onClick={() => runBriefRisks.mutate()}
            className="inline-flex items-center gap-2 rounded-lg border border-indigo-200 bg-white px-3.5 py-2 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
          >
            <Play className="h-3.5 w-3.5" />
            Generate Brief & Risks
          </button>
        </div>
      )}

      {/* Executive Brief */}
      {briefQuery.data && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-2">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-800">Executive Tender Brief</h3>
            <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-700">
              {briefQuery.data.verification_status}
            </span>
          </div>
          <p className="text-xs text-slate-700">{briefQuery.data.executive_summary}</p>
        </div>
      )}

      {/* Manual Requirement Add */}
      {canVerify && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addReq.mutate();
          }}
          className="flex flex-wrap items-center gap-2 rounded-xl border border-slate-200 bg-white p-4"
        >
          <input
            required
            placeholder="Add requirement manually..."
            value={newTitle}
            onChange={(e) => setNewTitle(e.target.value)}
            className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
          />
          <select
            value={newCategory}
            onChange={(e) => setNewCategory(e.target.value)}
            className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
          >
            <option value="MANDATORY_ELIGIBILITY">Mandatory Eligibility</option>
            <option value="TECHNICAL">Technical</option>
            <option value="FUNCTIONAL">Functional</option>
            <option value="SECURITY_COMPLIANCE">Security/Compliance</option>
            <option value="SLA_SUPPORT">SLA & Support</option>
            <option value="COMMERCIAL">Commercial</option>
          </select>
          <label className="flex items-center gap-1.5 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={newMandatory}
              onChange={(e) => setNewMandatory(e.target.checked)}
            />
            Mandatory Gate
          </label>
          <button
            type="submit"
            className="inline-flex items-center gap-1 rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white"
          >
            <Plus className="h-3.5 w-3.5" /> Add
          </button>
        </form>
      )}

      {/* Requirements Table */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Code & Ref</th>
              <th className="px-4 py-3">Requirement</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Mandatory Gate</th>
              <th className="px-4 py-3">Review</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {reqsQuery.data?.map((req) => (
              <tr key={req.id}>
                <td className="px-4 py-3 text-xs">
                  <div className="font-mono font-semibold text-indigo-700">{req.req_code}</div>
                  <div className="text-slate-500">
                    {req.source_page_number ? `p.${req.source_page_number}` : "manual"}{" "}
                    {req.source_clause_ref}
                  </div>
                </td>
                <td className="px-4 py-3">
                  <div className="font-medium text-slate-900">{req.title}</div>
                  <div className="text-xs text-slate-500">{req.category}</div>
                  {req.needs_revalidation && (
                    <span className="mt-1 inline-block rounded bg-purple-50 px-2 py-0.5 text-[11px] font-medium text-purple-700">
                      Needs Revalidation (Corrigendum)
                    </span>
                  )}
                </td>
                <td className="px-4 py-3 text-xs">
                  <span
                    className={`rounded-full px-2 py-0.5 font-medium ${
                      req.verification_status === "VERIFIED" ||
                      req.verification_status === "MANUALLY_ADDED"
                        ? "bg-emerald-50 text-emerald-700"
                        : req.verification_status === "REJECTED"
                        ? "bg-red-50 text-red-700"
                        : "bg-amber-50 text-amber-700"
                    }`}
                  >
                    {req.verification_status}
                  </span>
                </td>
                <td className="px-4 py-3 text-xs">
                  {req.is_mandatory ? (
                    <select
                      disabled={!canVerify}
                      value={req.eligibility_status}
                      onChange={(e) =>
                        patchReq.mutate({
                          id: req.id,
                          body: { eligibility_status: e.target.value },
                        })
                      }
                      className="rounded border border-slate-300 px-2 py-1 text-xs"
                    >
                      <option value="PENDING">PENDING</option>
                      <option value="MET">MET</option>
                      <option value="NOT_MET">NOT_MET</option>
                      <option value="WAIVED">WAIVED</option>
                    </select>
                  ) : (
                    <span className="text-slate-400">—</span>
                  )}
                </td>
                <td className="px-4 py-3">
                  {canVerify && (
                    <div className="flex gap-1.5">
                      <button
                        onClick={() =>
                          patchReq.mutate({
                            id: req.id,
                            body: { verification_status: "VERIFIED" },
                          })
                        }
                        className="inline-flex items-center gap-1 rounded border border-emerald-200 px-2 py-1 text-xs text-emerald-700 hover:bg-emerald-50"
                      >
                        <CheckCircle2 className="h-3 w-3" /> Verify
                      </button>
                      <button
                        onClick={() =>
                          patchReq.mutate({
                            id: req.id,
                            body: { verification_status: "REJECTED" },
                          })
                        }
                        className="rounded border border-red-200 px-2 py-1 text-xs text-red-700 hover:bg-red-50"
                      >
                        Reject
                      </button>
                    </div>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Risk Register */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
        <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          <AlertTriangle className="h-4 w-4 text-amber-600" />
          Identified Tender Risks ({risksQuery.data?.length ?? 0})
        </h3>
        <div className="space-y-2">
          {risksQuery.data?.map((risk) => (
            <div key={risk.id} className="rounded-lg border border-slate-100 bg-slate-50 p-3 text-xs">
              <div className="flex justify-between font-semibold">
                <span>
                  [{risk.category}] {risk.title}
                </span>
                <span className="text-amber-700">
                  {risk.severity} · {risk.verification_status}
                </span>
              </div>
              {risk.mitigation_plan && (
                <p className="mt-1 text-slate-600">Mitigation: {risk.mitigation_plan}</p>
              )}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
