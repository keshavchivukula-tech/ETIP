import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Download, RefreshCw } from "lucide-react";
import { apiRequest, getAccessToken } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";

interface ComplianceItem {
  id: string;
  req_code: string;
  requirement_title: string;
  source_page_number: number | null;
  source_clause_ref: string;
  is_mandatory: boolean;
  compliance_status: string;
  response_text: string;
  signed_off_by: string | null;
}

export const ComplianceMatrixTab: React.FC<{ tenderId: string }> = ({ tenderId }) => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const canEdit = hasRole(
    "ADMIN",
    "TENDER_MANAGER",
    "TECH_REVIEWER",
    "DELIVERY_PM",
    "COMMERCIAL_REVIEWER"
  );
  const [draftResponses, setDraftResponses] = useState<Record<string, string>>({});

  const matrixQuery = useQuery({
    queryKey: ["compliance-matrix", tenderId],
    queryFn: () => apiRequest<ComplianceItem[]>(`/tenders/${tenderId}/compliance-matrix`),
  });

  const buildMatrix = useMutation({
    mutationFn: () =>
      apiRequest<ComplianceItem[]>(`/tenders/${tenderId}/compliance-matrix/build`, {
        method: "POST",
      }),
    onSuccess: () =>
      void queryClient.invalidateQueries({ queryKey: ["compliance-matrix", tenderId] }),
  });

  const updateItem = useMutation({
    mutationFn: ({
      id,
      body,
    }: {
      id: string;
      body: { compliance_status?: string; response_text?: string; sign_off?: boolean };
    }) =>
      apiRequest(`/tenders/${tenderId}/compliance-matrix/${id}`, {
        method: "PATCH",
        body: JSON.stringify(body),
      }),
    onSuccess: () =>
      void queryClient.invalidateQueries({ queryKey: ["compliance-matrix", tenderId] }),
  });

  const handleDownloadXlsx = async () => {
    const token = getAccessToken();
    const resp = await fetch(`/api/v1/tenders/${tenderId}/compliance-matrix/export`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: "include",
    });
    if (!resp.ok) return;
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `compliance_matrix_${tenderId}.xlsx`;
    a.click();
    URL.revokeObjectURL(url);
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2">
          {canEdit && (
            <button
              onClick={() => buildMatrix.mutate()}
              className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Sync Compliance Matrix
            </button>
          )}
          <button
            onClick={() => void handleDownloadXlsx()}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
          >
            <Download className="h-3.5 w-3.5" />
            Export .XLSX
          </button>
        </div>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Req & Page</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Response Narrative</th>
              <th className="px-4 py-3">Sign-Off</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {matrixQuery.data?.map((item) => (
              <tr key={item.id}>
                <td className="px-4 py-3 text-xs">
                  <div className="font-mono font-semibold text-indigo-700">{item.req_code}</div>
                  <div className="font-medium text-slate-900">{item.requirement_title}</div>
                  <div className="text-slate-500">
                    {item.source_page_number ? `p.${item.source_page_number}` : ""}{" "}
                    {item.source_clause_ref}
                  </div>
                </td>
                <td className="px-4 py-3">
                  <select
                    disabled={!canEdit}
                    value={item.compliance_status}
                    onChange={(e) =>
                      updateItem.mutate({
                        id: item.id,
                        body: { compliance_status: e.target.value },
                      })
                    }
                    className="rounded border border-slate-300 px-2 py-1 text-xs"
                  >
                    <option value="COMPLIANT">COMPLIANT</option>
                    <option value="PARTIALLY_COMPLIANT">PARTIALLY_COMPLIANT</option>
                    <option value="COMPLIANT_WITH_CLARIFICATION">WITH_CLARIFICATION</option>
                    <option value="NON_COMPLIANT">NON_COMPLIANT</option>
                  </select>
                </td>
                <td className="px-4 py-3">
                  <textarea
                    rows={2}
                    disabled={!canEdit}
                    value={draftResponses[item.id] ?? item.response_text}
                    onChange={(e) =>
                      setDraftResponses((prev) => ({ ...prev, [item.id]: e.target.value }))
                    }
                    onBlur={() => {
                      const val = draftResponses[item.id];
                      if (val !== undefined && val !== item.response_text) {
                        updateItem.mutate({ id: item.id, body: { response_text: val } });
                      }
                    }}
                    className="w-full rounded border border-slate-200 px-2.5 py-1.5 text-xs"
                  />
                </td>
                <td className="px-4 py-3">
                  {item.signed_off_by ? (
                    <span className="inline-flex items-center gap-1 text-xs font-medium text-emerald-700">
                      <CheckCircle2 className="h-3.5 w-3.5" /> Signed
                    </span>
                  ) : (
                    canEdit && (
                      <button
                        onClick={() => updateItem.mutate({ id: item.id, body: { sign_off: true } })}
                        className="rounded border border-emerald-200 px-2.5 py-1 text-xs text-emerald-700 hover:bg-emerald-50"
                      >
                        Sign Off
                      </button>
                    )
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
