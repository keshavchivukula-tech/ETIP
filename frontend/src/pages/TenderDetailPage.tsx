import React, { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, ChevronLeft, ChevronRight, Upload } from "lucide-react";
import { ApiClientError, apiRequest } from "../api/client";
import { useAuth } from "../auth/AuthContext";
import { ApprovalsTab } from "../components/tender/ApprovalsTab";
import { BidNoBidTab } from "../components/tender/BidNoBidTab";
import { CapabilityMatchTab } from "../components/tender/CapabilityMatchTab";
import { CommercialsTab } from "../components/tender/CommercialsTab";
import { ComplianceMatrixTab } from "../components/tender/ComplianceMatrixTab";
import { RequirementsRisksTab } from "../components/tender/RequirementsRisksTab";
import { SubmissionPackageTab } from "../components/tender/SubmissionPackageTab";
import { TechnicalProposalTab } from "../components/tender/TechnicalProposalTab";

interface TenderDoc {
  id: string;
  filename: string;
  doc_category: string;
  version_no: number;
  parse_status: string;
  page_count: number;
  ocr_pages_count: number;
}

interface TenderDetail {
  id: string;
  tender_code: string;
  title: string;
  client_name: string;
  status: string;
  ai_policy: string;
  documents: TenderDoc[];
}

interface PageResponse {
  document_id: string;
  filename: string;
  page_number: number;
  total_pages: number;
  blocks: { id: string; section_path: string; content_text: string }[];
  image_base64: string | null;
}

type WorkspaceTab =
  | "DOCS"
  | "REQS"
  | "MATCH"
  | "BID_GATE"
  | "COMPLIANCE"
  | "PROPOSAL"
  | "COMMERCIALS"
  | "APPROVALS"
  | "SUBMISSION";

export const TenderDetailPage: React.FC = () => {
  const { tenderId } = useParams<{ tenderId: string }>();
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const canUpload = hasRole("ADMIN", "TENDER_MANAGER");

  const [tab, setTab] = useState<WorkspaceTab>("DOCS");
  const [docCategory, setDocCategory] = useState("MAIN_RFP");
  const [selectedDocId, setSelectedDocId] = useState<string | null>(null);
  const [pageNo, setPageNo] = useState(1);
  const [transitionError, setTransitionError] = useState<string | null>(null);

  const tenderQuery = useQuery({
    queryKey: ["tender", tenderId],
    queryFn: () => apiRequest<TenderDetail>(`/tenders/${tenderId}`),
    enabled: Boolean(tenderId),
    refetchInterval: (query) => {
      const docs = query.state.data?.documents ?? [];
      return docs.some((d) => d.parse_status === "QUEUED" || d.parse_status === "PROCESSING")
        ? 3000
        : false;
    },
  });

  const pageQuery = useQuery({
    queryKey: ["tender-doc-page", tenderId, selectedDocId, pageNo],
    queryFn: () =>
      apiRequest<PageResponse>(`/tenders/${tenderId}/documents/${selectedDocId}/page/${pageNo}`),
    enabled: Boolean(tenderId && selectedDocId),
  });

  const transitionMutation = useMutation({
    mutationFn: (target_status: string) =>
      apiRequest<TenderDetail>(`/tenders/${tenderId}/transition`, {
        method: "POST",
        body: JSON.stringify({ target_status }),
      }),
    onSuccess: () => {
      setTransitionError(null);
      void queryClient.invalidateQueries({ queryKey: ["tender", tenderId] });
    },
    onError: (err) =>
      setTransitionError(err instanceof ApiClientError ? err.message : "Transition blocked."),
  });

  const handleUpload = async (file: File) => {
    const form = new FormData();
    form.append("file", file);
    form.append("doc_category", docCategory);
    await apiRequest(`/tenders/${tenderId}/documents`, { method: "POST", body: form });
    void queryClient.invalidateQueries({ queryKey: ["tender", tenderId] });
  };

  const tender = tenderQuery.data;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <Link to="/tenders" className="inline-flex items-center gap-1 text-xs text-indigo-600">
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Tenders
          </Link>
          <h1 className="mt-1 text-xl font-bold text-slate-900">
            {tender ? `${tender.tender_code}: ${tender.title}` : "Loading Tender..."}
          </h1>
          {tender && (
            <div className="mt-1 flex flex-wrap gap-2 text-xs text-slate-600">
              <span>Client: {tender.client_name}</span>
              <span>·</span>
              <span className="font-semibold text-indigo-700">Stage: {tender.status}</span>
              <span>·</span>
              <span>Policy: {tender.ai_policy}</span>
            </div>
          )}
        </div>

        {tender && canUpload && (
          <div className="flex flex-wrap gap-2">
            {tender.status === "DOCS_PROCESSED" && (
              <button
                onClick={() => transitionMutation.mutate("ANALYSIS_REVIEW")}
                className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white"
              >
                Move to Analysis Review
              </button>
            )}
            {tender.status === "ANALYSIS_REVIEW" && (
              <button
                onClick={() => transitionMutation.mutate("BID_ASSESSMENT")}
                className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white"
              >
                Move to Bid/No-Bid Gate
              </button>
            )}
            {tender.status === "BID_ASSESSMENT" && (
              <button
                onClick={() => transitionMutation.mutate("PROPOSAL_DRAFTING")}
                className="rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white"
              >
                Unlock Proposal Drafting
              </button>
            )}
          </div>
        )}
      </div>

      {transitionError && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {transitionError}
        </div>
      )}

      {/* Workspace Tabs */}
      <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3">
        {(
          [
            ["DOCS", "Documents & Pages"],
            ["REQS", "Requirements & Risks (Mod 5–6)"],
            ["MATCH", "Capability Match (Mod 8)"],
            ["BID_GATE", "Bid / No-Bid Gate (Mod 9)"],
            ["COMPLIANCE", "Compliance Matrix (Mod 10)"],
            ["PROPOSAL", "Technical Proposal (Mod 11)"],
            ["COMMERCIALS", "Effort & Commercials (Mod 12)"],
            ["APPROVALS", "Review & Approvals (Mod 13)"],
            ["SUBMISSION", "Submission Package (Mod 14)"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`rounded-lg px-3.5 py-1.5 text-xs font-semibold ${
              tab === key
                ? "bg-indigo-600 text-white"
                : "border border-slate-200 bg-white text-slate-700 hover:bg-slate-50"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {tab === "DOCS" && (
        <div className="space-y-6">
          <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <h2 className="text-sm font-semibold text-slate-800">
                Tender Documents & Extraction Status
              </h2>
              {canUpload && (
                <div className="flex items-center gap-2">
                  <select
                    value={docCategory}
                    onChange={(e) => setDocCategory(e.target.value)}
                    className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs"
                  >
                    <option value="MAIN_RFP">Main RFP</option>
                    <option value="BOQ">Commercial BoQ</option>
                    <option value="ADDENDUM">Addendum</option>
                    <option value="CORRIGENDUM">Corrigendum</option>
                    <option value="NDA">NDA</option>
                  </select>
                  <label className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg bg-indigo-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700">
                    <Upload className="h-3.5 w-3.5" />
                    Upload File / ZIP
                    <input
                      type="file"
                      className="hidden"
                      onChange={(e) => {
                        const f = e.target.files?.[0];
                        if (f) void handleUpload(f);
                      }}
                    />
                  </label>
                </div>
              )}
            </div>

            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-3 py-2">Filename</th>
                  <th className="px-3 py-2">Category</th>
                  <th className="px-3 py-2">Status</th>
                  <th className="px-3 py-2">Pages (OCR)</th>
                  <th className="px-3 py-2">Inspect</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {tender?.documents.map((doc) => (
                  <tr key={doc.id}>
                    <td className="px-3 py-2 font-medium text-slate-900">
                      {doc.filename}{" "}
                      <span className="text-xs text-slate-400">v{doc.version_no}</span>
                    </td>
                    <td className="px-3 py-2 text-xs text-slate-600">{doc.doc_category}</td>
                    <td className="px-3 py-2 text-xs font-semibold">{doc.parse_status}</td>
                    <td className="px-3 py-2 text-xs text-slate-600">
                      {doc.page_count} ({doc.ocr_pages_count} OCR)
                    </td>
                    <td className="px-3 py-2">
                      <button
                        disabled={doc.parse_status !== "COMPLETED"}
                        onClick={() => {
                          setSelectedDocId(doc.id);
                          setPageNo(1);
                        }}
                        className="rounded border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                      >
                        Inspect Pages
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {selectedDocId && pageQuery.data && (
            <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="text-sm font-semibold text-slate-800">
                  Page Provenance Inspector: {pageQuery.data.filename}
                </h3>
                <div className="flex items-center gap-2">
                  <button
                    disabled={pageNo <= 1}
                    onClick={() => setPageNo((p) => Math.max(1, p - 1))}
                    className="rounded border p-1 disabled:opacity-40"
                  >
                    <ChevronLeft className="h-4 w-4" />
                  </button>
                  <span className="text-xs font-medium">
                    Page {pageQuery.data.page_number} / {pageQuery.data.total_pages}
                  </span>
                  <button
                    disabled={pageNo >= pageQuery.data.total_pages}
                    onClick={() => setPageNo((p) => p + 1)}
                    className="rounded border p-1 disabled:opacity-40"
                  >
                    <ChevronRight className="h-4 w-4" />
                  </button>
                </div>
              </div>
              <div className="grid gap-4 lg:grid-cols-2">
                <div className="max-h-[540px] overflow-y-auto rounded-lg border border-slate-100 bg-slate-50 p-4 space-y-3">
                  {pageQuery.data.blocks.map((blk) => (
                    <div key={blk.id} className="rounded bg-white p-3 text-xs shadow-sm">
                      <div className="font-mono text-[11px] text-indigo-600">{blk.section_path}</div>
                      <pre className="mt-1 whitespace-pre-wrap font-sans text-slate-800">
                        {blk.content_text}
                      </pre>
                    </div>
                  ))}
                </div>
                <div className="flex max-h-[540px] items-start justify-center overflow-y-auto rounded-lg border border-slate-100 bg-slate-100 p-3">
                  {pageQuery.data.image_base64 ? (
                    <img
                      src={`data:image/png;base64,${pageQuery.data.image_base64}`}
                      alt={`Page ${pageQuery.data.page_number}`}
                      className="max-w-full rounded shadow"
                    />
                  ) : (
                    <div className="py-20 text-xs text-slate-500">
                      Visual page preview available for PDF documents.
                    </div>
                  )}
                </div>
              </div>
            </div>
          )}
        </div>
      )}

      {tab === "REQS" && tenderId && <RequirementsRisksTab tenderId={tenderId} />}
      {tab === "MATCH" && tenderId && <CapabilityMatchTab tenderId={tenderId} />}
      {tab === "BID_GATE" && tenderId && <BidNoBidTab tenderId={tenderId} />}
      {tab === "COMPLIANCE" && tenderId && <ComplianceMatrixTab tenderId={tenderId} />}
      {tab === "PROPOSAL" && tenderId && <TechnicalProposalTab tenderId={tenderId} />}
      {tab === "COMMERCIALS" && tenderId && <CommercialsTab tenderId={tenderId} />}
      {tab === "APPROVALS" && tenderId && <ApprovalsTab tenderId={tenderId} />}
      {tab === "SUBMISSION" && tenderId && <SubmissionPackageTab tenderId={tenderId} />}
    </div>
  );
};
