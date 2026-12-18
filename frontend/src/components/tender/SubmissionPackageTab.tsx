import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Archive, CheckSquare, Download, Send } from "lucide-react";
import { ApiClientError, apiRequest, getAccessToken } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";

interface ChecklistItem {
  code: string;
  label: string;
  required: boolean;
  completed: boolean;
  notes: string;
}

interface SubmissionPackage {
  id: string;
  version_no: number;
  checklist_json: ChecklistItem[];
  bundle_ready: boolean;
  manifest_json: { artifacts?: { filename: string; sha256: string }[] };
  submitted_at: string | null;
  submission_channel: string;
  acknowledgement_ref: string;
}

export const SubmissionPackageTab: React.FC<{ tenderId: string }> = ({ tenderId }) => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const isTM = hasRole("ADMIN", "TENDER_MANAGER");
  const canRecordOutcome = hasRole("ADMIN", "TENDER_MANAGER", "MGMT_APPROVER");

  const [channel, setChannel] = useState("Client Procurement Portal");
  const [ackRef, setAckRef] = useState("");
  const [outcome, setOutcome] = useState("WON");
  const [outcomeNotes, setOutcomeNotes] = useState("");
  const [promoteLesson, setPromoteLesson] = useState(true);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const pkgQuery = useQuery({
    queryKey: ["submission-package", tenderId],
    queryFn: () => apiRequest<SubmissionPackage>(`/tenders/${tenderId}/submission-package`),
  });

  const updateChecklist = useMutation({
    mutationFn: (items: ChecklistItem[]) =>
      apiRequest<SubmissionPackage>(`/tenders/${tenderId}/submission-package/checklist`, {
        method: "PUT",
        body: JSON.stringify({ items }),
      }),
    onSuccess: () =>
      void queryClient.invalidateQueries({ queryKey: ["submission-package", tenderId] }),
  });

  const buildBundle = useMutation({
    mutationFn: () =>
      apiRequest<SubmissionPackage>(`/tenders/${tenderId}/submission-package/build`, {
        method: "POST",
      }),
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["submission-package", tenderId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Build blocked."),
  });

  const recordManual = useMutation({
    mutationFn: () =>
      apiRequest(`/tenders/${tenderId}/submission-package/record-manual`, {
        method: "POST",
        body: JSON.stringify({ submission_channel: channel, acknowledgement_ref: ackRef }),
      }),
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["submission-package", tenderId] });
      void queryClient.invalidateQueries({ queryKey: ["tender", tenderId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to record."),
  });

  const recordOutcome = useMutation({
    mutationFn: () =>
      apiRequest(`/tenders/${tenderId}/outcome`, {
        method: "POST",
        body: JSON.stringify({
          outcome,
          outcome_notes: outcomeNotes,
          promote_lesson_to_knowledge: promoteLesson,
        }),
      }),
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["tender", tenderId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Failed outcome."),
  });

  const handleDownloadZip = async (pkgId: string, ver: number) => {
    const token = getAccessToken();
    const resp = await fetch(`/api/v1/tenders/${tenderId}/submission-package/download/${pkgId}`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: "include",
    });
    if (!resp.ok) return;
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = `submission_bundle_v${ver}.zip`;
    a.click();
    URL.revokeObjectURL(url);
  };

  const pkg = pkgQuery.data;

  return (
    <div className="space-y-6">
      {errorMsg && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      {/* Checklist */}
      {pkg && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <div className="flex items-center justify-between">
            <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-800">
              <CheckSquare className="h-4 w-4 text-indigo-600" />
              Pre-Submission Checklist (Manual Submission Governance)
            </h3>
            {isTM && (
              <div className="flex gap-2">
                <button
                  onClick={() => buildBundle.mutate()}
                  className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white"
                >
                  <Archive className="h-3.5 w-3.5" /> Compile ZIP Package
                </button>
                {pkg.bundle_ready && (
                  <button
                    onClick={() => void handleDownloadZip(pkg.id, pkg.version_no)}
                    className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3.5 py-2 text-xs font-semibold text-slate-700"
                  >
                    <Download className="h-3.5 w-3.5" /> Download ZIP v{pkg.version_no}
                  </button>
                )}
              </div>
            )}
          </div>

          <div className="space-y-2">
            {pkg.checklist_json.map((item, idx) => (
              <label
                key={item.code}
                className="flex items-center gap-3 rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs"
              >
                <input
                  type="checkbox"
                  disabled={!isTM}
                  checked={item.completed}
                  onChange={(e) => {
                    const next = pkg.checklist_json.map((it, i) =>
                      i === idx ? { ...it, completed: e.target.checked } : it
                    );
                    updateChecklist.mutate(next);
                  }}
                />
                <span className="font-medium text-slate-800">{item.label}</span>
              </label>
            ))}
          </div>

          {pkg.manifest_json?.artifacts && pkg.manifest_json.artifacts.length > 0 && (
            <div className="rounded-lg bg-emerald-50 p-3 text-xs text-emerald-900">
              <div className="font-semibold">Compiled Manifest Artifacts:</div>
              <ul className="mt-1 space-y-1 font-mono text-[11px]">
                {pkg.manifest_json.artifacts.map((a) => (
                  <li key={a.filename}>
                    {a.filename} (sha256: {a.sha256.slice(0, 12)}...)
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

      {/* Manual Submission Proof */}
      {isTM && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            recordManual.mutate();
          }}
          className="rounded-xl border border-slate-200 bg-white p-5 space-y-3"
        >
          <h3 className="text-sm font-semibold text-slate-800">
            Record Manual Submission Proof (ETIP Never Auto-Submits)
          </h3>
          {pkg?.submitted_at ? (
            <div className="rounded bg-emerald-50 px-3 py-2 text-xs text-emerald-800">
              Submitted manually via <strong>{pkg.submission_channel}</strong> · Ref:{" "}
              <strong>{pkg.acknowledgement_ref}</strong> at{" "}
              {new Date(pkg.submitted_at).toLocaleString()}
            </div>
          ) : (
            <div className="grid gap-3 md:grid-cols-3">
              <input
                required
                value={channel}
                onChange={(e) => setChannel(e.target.value)}
                placeholder="Submission Portal / Email"
                className="rounded border border-slate-300 px-3 py-2 text-xs"
              />
              <input
                required
                value={ackRef}
                onChange={(e) => setAckRef(e.target.value)}
                placeholder="Acknowledgement / Receipt ID"
                className="rounded border border-slate-300 px-3 py-2 text-xs"
              />
              <button
                type="submit"
                className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-800 px-4 py-2 text-xs font-semibold text-white"
              >
                <Send className="h-3.5 w-3.5" /> Record Manual Submission
              </button>
            </div>
          )}
        </form>
      )}

      {/* Final Outcome & Lessons Learned */}
      {canRecordOutcome && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            recordOutcome.mutate();
          }}
          className="rounded-xl border border-slate-200 bg-white p-5 space-y-3"
        >
          <h3 className="text-sm font-semibold text-slate-800">
            Final Tender Outcome & Lessons Learned (Module 15)
          </h3>
          <div className="grid gap-3 md:grid-cols-3">
            <select
              value={outcome}
              onChange={(e) => setOutcome(e.target.value)}
              className="rounded border border-slate-300 px-3 py-2 text-xs"
            >
              <option value="WON">WON</option>
              <option value="LOST">LOST</option>
              <option value="NO_BID">NO_BID</option>
              <option value="CANCELLED">CANCELLED</option>
            </select>
            <input
              value={outcomeNotes}
              onChange={(e) => setOutcomeNotes(e.target.value)}
              placeholder="Outcome rationale / feedback / competitor insights..."
              className="md:col-span-2 rounded border border-slate-300 px-3 py-2 text-xs"
            />
          </div>
          <label className="flex items-center gap-2 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={promoteLesson}
              onChange={(e) => setPromoteLesson(e.target.checked)}
            />
            Promote outcome notes to Espirit Knowledge Repository as reusable Lessons Learned
          </label>
          <button
            type="submit"
            className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white"
          >
            Save Final Outcome
          </button>
        </form>
      )}
    </div>
  );
};
