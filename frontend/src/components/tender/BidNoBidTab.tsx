import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiClientError, apiRequest } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";

interface ScoringWeights {
  criteria: { code: string; name: string; weight_pct: number }[];
  min_go_score: number;
}

interface BidAssessment {
  id: string;
  version_no: number;
  weighted_score: number;
  hard_gate_passed: boolean;
  failed_mandatory_count: number;
  recommendation: string;
  decision: string;
  exception_justification: string;
  score_items: {
    criterion_code: string;
    criterion_name: string;
    weight_pct: number;
    raw_score: number;
    weighted_value: number;
  }[];
}

export const BidNoBidTab: React.FC<{ tenderId: string }> = ({ tenderId }) => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const canScore = hasRole("ADMIN", "TENDER_MANAGER");
  const canDecide = hasRole("ADMIN", "MGMT_APPROVER");

  const [scores, setScores] = useState<Record<string, number>>({});
  const [exceptionReason, setExceptionReason] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const weightsQuery = useQuery({
    queryKey: ["scoring-weights"],
    queryFn: () => apiRequest<ScoringWeights>("/config/scoring-weights"),
  });

  const assessmentQuery = useQuery({
    queryKey: ["bid-assessment", tenderId],
    queryFn: () => apiRequest<BidAssessment | null>(`/tenders/${tenderId}/bid-assessment`),
  });

  const saveScore = useMutation({
    mutationFn: () =>
      apiRequest<BidAssessment>(`/tenders/${tenderId}/bid-assessment`, {
        method: "PUT",
        body: JSON.stringify({
          scores: (weightsQuery.data?.criteria ?? []).map((c) => ({
            criterion_code: c.code,
            raw_score: scores[c.code] ?? 7,
            rationale: "",
          })),
        }),
      }),
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["bid-assessment", tenderId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to score."),
  });

  const submitDecision = useMutation({
    mutationFn: (decision: "APPROVED_BID" | "NO_BID" | "EXCEPTION_APPROVED") =>
      apiRequest<BidAssessment>(`/tenders/${tenderId}/bid-assessment/decide`, {
        method: "POST",
        body: JSON.stringify({ decision, exception_justification: exceptionReason }),
      }),
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["bid-assessment", tenderId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Decision failed."),
  });

  const assessment = assessmentQuery.data;

  return (
    <div className="space-y-6">
      {errorMsg && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      {assessment && (
        <div
          className={`rounded-xl border p-4 ${
            assessment.hard_gate_passed
              ? "border-emerald-200 bg-emerald-50 text-emerald-900"
              : "border-red-200 bg-red-50 text-red-900"
          }`}
        >
          <div className="flex flex-wrap items-center justify-between gap-2 text-sm font-semibold">
            <span>
              Hard Eligibility Gate:{" "}
              {assessment.hard_gate_passed
                ? "PASSED"
                : `BLOCKED (${assessment.failed_mandatory_count} mandatory requirement(s) failed/pending)`}
            </span>
            <span>
              Weighted Score: {assessment.weighted_score} / 100 · Recommendation:{" "}
              {assessment.recommendation} · Decision: {assessment.decision}
            </span>
          </div>
        </div>
      )}

      {weightsQuery.data && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <h3 className="text-sm font-semibold text-slate-800">
            Bid Qualification Scorecard (Min Go Score: {weightsQuery.data.min_go_score})
          </h3>
          <div className="space-y-3">
            {weightsQuery.data.criteria.map((c) => (
              <div key={c.code} className="grid items-center gap-3 md:grid-cols-3">
                <div className="text-sm font-medium text-slate-800">
                  {c.name} <span className="text-xs text-slate-500">({c.weight_pct}%)</span>
                </div>
                <input
                  type="number"
                  min={0}
                  max={10}
                  step={0.5}
                  disabled={!canScore}
                  value={scores[c.code] ?? 7}
                  onChange={(e) =>
                    setScores((prev) => ({ ...prev, [c.code]: Number(e.target.value) }))
                  }
                  className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm"
                />
                <div className="text-xs text-slate-500">
                  Weighted:{" "}
                  {((((scores[c.code] ?? 7) / 10) * c.weight_pct)).toFixed(2)} pts
                </div>
              </div>
            ))}
          </div>
          {canScore && (
            <button
              onClick={() => saveScore.mutate()}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
            >
              Compute & Save Assessment
            </button>
          )}
        </div>
      )}

      {canDecide && assessment && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
          <h3 className="text-sm font-semibold text-slate-800">Management Approver Gate Decision</h3>
          <textarea
            placeholder="Required only if overriding a failed mandatory gate via Exception Approval..."
            value={exceptionReason}
            onChange={(e) => setExceptionReason(e.target.value)}
            rows={2}
            className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <div className="flex flex-wrap gap-2">
            <button
              disabled={!assessment.hard_gate_passed}
              onClick={() => submitDecision.mutate("APPROVED_BID")}
              className="rounded-lg bg-emerald-600 px-3.5 py-2 text-xs font-semibold text-white disabled:opacity-40"
            >
              Approve BID
            </button>
            <button
              onClick={() => submitDecision.mutate("NO_BID")}
              className="rounded-lg bg-slate-700 px-3.5 py-2 text-xs font-semibold text-white"
            >
              Approve NO-BID
            </button>
            {!assessment.hard_gate_passed && (
              <button
                onClick={() => submitDecision.mutate("EXCEPTION_APPROVED")}
                className="rounded-lg bg-amber-600 px-3.5 py-2 text-xs font-semibold text-white"
              >
                Log Hard-Gate Exception & Proceed
              </button>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
