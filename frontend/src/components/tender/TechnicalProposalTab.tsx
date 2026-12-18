import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, Lock, Play, Plus } from "lucide-react";
import { apiRequest, getAccessToken } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";

interface ProposalSection {
  id: string;
  section_order: number;
  section_title: string;
  content_md: string;
  grounding_status: string;
  review_status: string;
}

interface ProposalVersion {
  id: string;
  version_no: number;
  title: string;
  is_locked: boolean;
  sections: ProposalSection[];
}

export const TechnicalProposalTab: React.FC<{ tenderId: string }> = ({ tenderId }) => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const canEdit = hasRole("ADMIN", "TENDER_MANAGER", "TECH_REVIEWER", "DELIVERY_PM");

  const [newTitle, setNewTitle] = useState("Technical Proposal");
  const [draftEdits, setDraftEdits] = useState<Record<string, string>>({});

  const proposalsQuery = useQuery({
    queryKey: ["proposals", tenderId],
    queryFn: () => apiRequest<ProposalVersion[]>(`/tenders/${tenderId}/proposals`),
  });

  const createProposal = useMutation({
    mutationFn: () =>
      apiRequest<ProposalVersion>(`/tenders/${tenderId}/proposals`, {
        method: "POST",
        body: JSON.stringify({ title: newTitle }),
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["proposals", tenderId] }),
  });

  const draftSection = useMutation({
    mutationFn: ({ verId, secId }: { verId: string; secId: string }) =>
      apiRequest(`/tenders/${tenderId}/proposals/${verId}/sections/${secId}/draft`, {
        method: "POST",
      }),
  });

  const saveSection = useMutation({
    mutationFn: ({
      verId,
      secId,
      content_md,
      mark_reviewed,
    }: {
      verId: string;
      secId: string;
      content_md?: string;
      mark_reviewed?: boolean;
    }) =>
      apiRequest(`/tenders/${tenderId}/proposals/${verId}/sections/${secId}`, {
        method: "PATCH",
        body: JSON.stringify({ content_md, mark_reviewed }),
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["proposals", tenderId] }),
  });

  const handleExportDocx = async (verId: string, verNo: number) => {
    const token = getAccessToken();
    const resp = await fetch(`/api/v1/tenders/${tenderId}/proposals/${verId}/export-docx`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: "include",
    });
    if (!resp.ok) return;
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `proposal_v${verNo}.docx`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const active = proposalsQuery.data?.[0];

  return (
    <div className="space-y-5">
      {!active ? (
        <div className="rounded-xl border border-slate-200 bg-white p-6 space-y-4">
          <h3 className="text-sm font-semibold text-slate-800">Initialize Technical Proposal</h3>
          {canEdit && (
            <div className="flex gap-2">
              <input
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                className="flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                onClick={() => createProposal.mutate()}
                className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white"
              >
                <Plus className="h-3.5 w-3.5" /> Create Proposal v1
              </button>
            </div>
          )}
        </div>
      ) : (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-slate-200 bg-white p-4">
            <div className="flex items-center gap-2">
              <span className="font-semibold text-slate-900">
                {active.title} (v{active.version_no})
              </span>
              {active.is_locked && (
                <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700">
                  <Lock className="h-3 w-3" /> Approved & Locked
                </span>
              )}
            </div>
            <button
              onClick={() => void handleExportDocx(active.id, active.version_no)}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50"
            >
              <Download className="h-3.5 w-3.5" /> Export .DOCX
            </button>
          </div>

          {active.sections.map((sec) => (
            <div key={sec.id} className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <h4 className="text-sm font-semibold text-slate-900">
                  {sec.section_order}. {sec.section_title}
                </h4>
                <div className="flex items-center gap-2 text-xs">
                  <span
                    className={`rounded-full px-2.5 py-0.5 font-medium ${
                      sec.grounding_status === "PASSED"
                        ? "bg-emerald-50 text-emerald-700"
                        : sec.grounding_status === "WARNINGS"
                        ? "bg-amber-50 text-amber-700"
                        : "bg-red-50 text-red-700"
                    }`}
                  >
                    Grounding: {sec.grounding_status}
                  </span>
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-600">
                    {sec.review_status}
                  </span>
                </div>
              </div>

              <textarea
                rows={6}
                disabled={!canEdit || active.is_locked}
                value={draftEdits[sec.id] ?? sec.content_md}
                onChange={(e) =>
                  setDraftEdits((prev) => ({ ...prev, [sec.id]: e.target.value }))
                }
                placeholder="Draft grounded content citing verified Knowledge items as [KR:<id>]..."
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />

              {canEdit && !active.is_locked && (
                <div className="flex flex-wrap gap-2">
                  <button
                    onClick={() => draftSection.mutate({ verId: active.id, secId: sec.id })}
                    className="inline-flex items-center gap-1 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white"
                  >
                    <Play className="h-3 w-3" /> AI Grounded Draft
                  </button>
                  <button
                    onClick={() =>
                      saveSection.mutate({
                        verId: active.id,
                        secId: sec.id,
                        content_md: draftEdits[sec.id] ?? sec.content_md,
                      })
                    }
                    className="rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-semibold text-slate-700"
                  >
                    Save & Validate Citations
                  </button>
                  <button
                    onClick={() =>
                      saveSection.mutate({
                        verId: active.id,
                        secId: sec.id,
                        mark_reviewed: true,
                      })
                    }
                    className="rounded-lg border border-emerald-200 px-3 py-1.5 text-xs font-semibold text-emerald-700"
                  >
                    Mark Reviewed
                  </button>
                </div>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
