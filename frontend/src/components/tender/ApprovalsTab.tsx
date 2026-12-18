import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, MessageSquare, Send } from "lucide-react";
import { ApiClientError, apiRequest } from "../../api/client";
import { RoleCode, useAuth } from "../../auth/AuthContext";

interface ApprovalItem {
  id: string;
  stage: string;
  status: string;
  assigned_role: RoleCode;
  comments: string;
  decided_at: string | null;
}

interface ReviewComment {
  id: string;
  target_type: string;
  body: string;
  is_resolved: boolean;
  created_at: string;
}

export const ApprovalsTab: React.FC<{ tenderId: string }> = ({ tenderId }) => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const canSubmit = hasRole("ADMIN", "TENDER_MANAGER");
  const [commentByStage, setCommentByStage] = useState<Record<string, string>>({});
  const [newComment, setNewComment] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const approvalsQuery = useQuery({
    queryKey: ["approvals", tenderId],
    queryFn: () => apiRequest<ApprovalItem[]>(`/tenders/${tenderId}/approvals`),
  });

  const commentsQuery = useQuery({
    queryKey: ["comments", tenderId],
    queryFn: () => apiRequest<ReviewComment[]>(`/tenders/${tenderId}/comments`),
  });

  const submitCycle = useMutation({
    mutationFn: () =>
      apiRequest(`/tenders/${tenderId}/approvals/submit`, {
        method: "POST",
        body: JSON.stringify({}),
      }),
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["approvals", tenderId] });
      void queryClient.invalidateQueries({ queryKey: ["tender", tenderId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to submit."),
  });

  const decideStage = useMutation({
    mutationFn: ({
      reqId,
      decision,
      comments,
    }: {
      reqId: string;
      decision: "APPROVED" | "CHANGES_REQUESTED";
      comments: string;
    }) =>
      apiRequest(`/tenders/${tenderId}/approvals/${reqId}/decide`, {
        method: "POST",
        body: JSON.stringify({ decision, comments }),
      }),
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["approvals", tenderId] });
      void queryClient.invalidateQueries({ queryKey: ["tender", tenderId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Decision failed."),
  });

  const addComment = useMutation({
    mutationFn: () =>
      apiRequest(`/tenders/${tenderId}/comments`, {
        method: "POST",
        body: JSON.stringify({
          target_type: "PROPOSAL_SECTION",
          target_id: tenderId,
          body: newComment,
        }),
      }),
    onSuccess: () => {
      setNewComment("");
      void queryClient.invalidateQueries({ queryKey: ["comments", tenderId] });
    },
  });

  return (
    <div className="space-y-6">
      {errorMsg && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      <div className="flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-slate-800">
            Multi-Role Sign-Off Gates (Module 13)
          </h3>
          <p className="text-xs text-slate-500">
            Management Final Approval locks the proposal & commercial snapshot.
          </p>
        </div>
        {canSubmit && (
          <button
            onClick={() => submitCycle.mutate()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Send className="h-3.5 w-3.5" /> Submit / Restart Approval Cycle
          </button>
        )}
      </div>

      <div className="grid gap-4 md:grid-cols-2">
        {approvalsQuery.data?.map((req) => {
          const canAct = hasRole("ADMIN", req.assigned_role);
          return (
            <div key={req.id} className="rounded-xl border border-slate-200 bg-white p-4 space-y-3">
              <div className="flex items-center justify-between">
                <div>
                  <div className="text-sm font-semibold text-slate-900">{req.stage}</div>
                  <div className="text-xs text-slate-500">Assigned Role: {req.assigned_role}</div>
                </div>
                <span
                  className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${
                    req.status === "APPROVED"
                      ? "bg-emerald-50 text-emerald-700"
                      : req.status === "CHANGES_REQUESTED"
                      ? "bg-amber-50 text-amber-700"
                      : "bg-slate-100 text-slate-700"
                  }`}
                >
                  {req.status}
                </span>
              </div>

              {req.comments && <p className="text-xs text-slate-600">Note: {req.comments}</p>}

              {canAct && req.status === "PENDING" && (
                <div className="space-y-2 border-t border-slate-100 pt-2">
                  <input
                    placeholder="Approval / change request comment..."
                    value={commentByStage[req.id] ?? ""}
                    onChange={(e) =>
                      setCommentByStage((prev) => ({ ...prev, [req.id]: e.target.value }))
                    }
                    className="w-full rounded border border-slate-300 px-2.5 py-1.5 text-xs"
                  />
                  <div className="flex gap-2">
                    <button
                      onClick={() =>
                        decideStage.mutate({
                          reqId: req.id,
                          decision: "APPROVED",
                          comments: commentByStage[req.id] ?? "",
                        })
                      }
                      className="inline-flex items-center gap-1 rounded bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" /> Approve
                    </button>
                    <button
                      onClick={() =>
                        decideStage.mutate({
                          reqId: req.id,
                          decision: "CHANGES_REQUESTED",
                          comments: commentByStage[req.id] ?? "",
                        })
                      }
                      className="rounded border border-amber-300 px-3 py-1.5 text-xs font-semibold text-amber-800"
                    >
                      Request Changes
                    </button>
                  </div>
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* Review Comment Threads */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
        <h4 className="flex items-center gap-2 text-sm font-semibold text-slate-800">
          <MessageSquare className="h-4 w-4 text-indigo-600" /> Review Comments
        </h4>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            addComment.mutate();
          }}
          className="flex gap-2"
        >
          <input
            required
            value={newComment}
            onChange={(e) => setNewComment(e.target.value)}
            placeholder="Add review comment..."
            className="flex-1 rounded-lg border border-slate-300 px-3 py-1.5 text-xs"
          />
          <button
            type="submit"
            className="rounded-lg bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white"
          >
            Post
          </button>
        </form>
        <div className="space-y-2">
          {commentsQuery.data?.map((c) => (
            <div key={c.id} className="rounded bg-slate-50 px-3 py-2 text-xs text-slate-700">
              <span className="font-mono text-[11px] text-slate-500">
                {new Date(c.created_at).toLocaleString()} ·{" "}
              </span>
              {c.body}
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};
