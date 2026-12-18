import React from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, CheckSquare, Clock, FileText, FolderKanban, TrendingUp } from "lucide-react";
import { apiRequest } from "../api/client";
import { useAuth } from "../auth/AuthContext";

interface DashboardOverview {
  active_tenders_count: number;
  tenders_by_stage: Record<string, number>;
  upcoming_deadlines_7d: {
    tender_id: string;
    tender_code: string;
    title: string;
    hours_remaining: number;
    status: string;
  }[];
  pending_approvals_for_me: {
    approval_id: string;
    tender_id: string;
    tender_code: string;
    stage: string;
  }[];
  missing_evidence_count: number;
  expiring_certs_60d_count: number;
  win_rate_pct: number;
  pipeline_bid_total: string | null;
}

export const DashboardPage: React.FC = () => {
  const { user } = useAuth();

  const overviewQuery = useQuery({
    queryKey: ["dashboard-overview"],
    queryFn: () => apiRequest<DashboardOverview>("/dashboard/overview"),
  });

  const data = overviewQuery.data;

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Welcome, {user?.full_name}</h1>
        <p className="mt-1 text-sm text-slate-600">
          Role-scoped Tender Intelligence Dashboard · Active Roles: {user?.roles.join(", ")}
        </p>
      </div>

      {/* KPI Row */}
      {data && (
        <div className="grid gap-4 md:grid-cols-4">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Active Tenders</div>
            <div className="mt-1 text-2xl font-bold text-slate-900">{data.active_tenders_count}</div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Pending My Approval</div>
            <div className="mt-1 text-2xl font-bold text-indigo-600">
              {data.pending_approvals_for_me.length}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Missing Evidence Gaps</div>
            <div className="mt-1 text-2xl font-bold text-red-600">{data.missing_evidence_count}</div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">
              {data.pipeline_bid_total !== null ? "Active Pipeline Value" : "Historical Win Rate"}
            </div>
            <div className="mt-1 text-2xl font-bold text-emerald-700">
              {data.pipeline_bid_total !== null ? data.pipeline_bid_total : `${data.win_rate_pct}%`}
            </div>
          </div>
        </div>
      )}

      {/* Alerts & Tasks */}
      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-800">
            <Clock className="h-4 w-4 text-amber-600" />
            Upcoming Submission Deadlines (Next 7 Days)
          </h2>
          {data?.upcoming_deadlines_7d.length ? (
            <div className="space-y-2">
              {data.upcoming_deadlines_7d.map((d) => (
                <Link
                  key={d.tender_id}
                  to={`/tenders/${d.tender_id}`}
                  className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2 text-xs hover:border-indigo-200"
                >
                  <span>
                    <strong className="text-indigo-700">{d.tender_code}</strong> · {d.title}
                  </span>
                  <span className="font-semibold text-amber-700">{d.hours_remaining}h left</span>
                </Link>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">No submissions due in the next 7 days.</p>
          )}
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
          <h2 className="flex items-center gap-2 text-sm font-semibold text-slate-800">
            <CheckSquare className="h-4 w-4 text-indigo-600" />
            My Pending Review & Approval Tasks
          </h2>
          {data?.pending_approvals_for_me.length ? (
            <div className="space-y-2">
              {data.pending_approvals_for_me.map((a) => (
                <Link
                  key={a.approval_id}
                  to={`/tenders/${a.tender_id}`}
                  className="flex items-center justify-between rounded-lg border border-indigo-100 bg-indigo-50 px-3 py-2 text-xs"
                >
                  <span className="font-semibold text-indigo-900">{a.tender_code}</span>
                  <span className="text-indigo-700">Stage: {a.stage}</span>
                </Link>
              ))}
            </div>
          ) : (
            <p className="text-xs text-slate-500">No pending approvals assigned to your role.</p>
          )}
        </div>
      </div>

      {data && data.expiring_certs_60d_count > 0 && (
        <div className="flex items-center gap-2 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800">
          <AlertTriangle className="h-4 w-4" />
          {data.expiring_certs_60d_count} Knowledge Repository certificate(s)/policy(ies) expired or expiring within 60 days.
        </div>
      )}

      {/* Quick Shortcuts */}
      <div className="grid gap-4 md:grid-cols-3">
        <Link to="/tenders" className="rounded-xl border border-slate-200 bg-white p-4 hover:border-indigo-300">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
            <FileText className="h-4 w-4 text-indigo-600" /> Tenders Workspace
          </div>
        </Link>
        <Link to="/knowledge" className="rounded-xl border border-slate-200 bg-white p-4 hover:border-indigo-300">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
            <FolderKanban className="h-4 w-4 text-indigo-600" /> Knowledge Repository
          </div>
        </Link>
        <Link to="/reports" className="rounded-xl border border-slate-200 bg-white p-4 hover:border-indigo-300">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
            <TrendingUp className="h-4 w-4 text-indigo-600" /> History & Reports
          </div>
        </Link>
      </div>
    </div>
  );
};
