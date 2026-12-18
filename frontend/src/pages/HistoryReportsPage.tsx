import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { apiRequest, getAccessToken } from "../api/client";

interface HistoryResponse {
  kpis: {
    total_tenders: number;
    active_count: number;
    won_count: number;
    lost_count: number;
    no_bid_count: number;
    win_rate_pct: number;
  };
  items: {
    id: string;
    tender_code: string;
    title: string;
    client_name: string;
    status: string;
    outcome: string | null;
    outcome_notes: string;
    currency: string;
    updated_at: string;
  }[];
}

export const HistoryReportsPage: React.FC = () => {
  const [clientFilter, setClientFilter] = useState("");
  const [outcomeFilter, setOutcomeFilter] = useState("");

  const historyQuery = useQuery({
    queryKey: ["tender-history", clientFilter, outcomeFilter],
    queryFn: () => {
      const params = new URLSearchParams();
      if (clientFilter) params.set("client", clientFilter);
      if (outcomeFilter) params.set("outcome", outcomeFilter);
      const qs = params.toString();
      return apiRequest<HistoryResponse>(`/reports/tender-history${qs ? `?${qs}` : ""}`);
    },
  });

  const handleExportCsv = async () => {
    const token = getAccessToken();
    const resp = await fetch("/api/v1/reports/export", {
      headers: token ? { Authorization: `Bearer ${token}` } : {},
      credentials: "include",
    });
    if (!resp.ok) return;
    const blob = await resp.blob();
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = "etip_tender_history.csv";
    a.click();
    URL.revokeObjectURL(url);
  };

  const kpis = historyQuery.data?.kpis;

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">
            Tender History & Reporting (Module 15)
          </h1>
          <p className="text-sm text-slate-600">
            Institutional archive of tenders, win/loss ratios, and outcome lessons learned.
          </p>
        </div>
        <button
          onClick={() => void handleExportCsv()}
          className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3.5 py-2 text-xs font-semibold text-slate-700 hover:bg-slate-50"
        >
          <Download className="h-3.5 w-3.5" /> Export CSV Report
        </button>
      </div>

      {kpis && (
        <div className="grid gap-4 md:grid-cols-5">
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Total Tenders</div>
            <div className="mt-1 text-2xl font-bold text-slate-900">{kpis.total_tenders}</div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Active</div>
            <div className="mt-1 text-2xl font-bold text-indigo-600">{kpis.active_count}</div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Won</div>
            <div className="mt-1 text-2xl font-bold text-emerald-600">{kpis.won_count}</div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Lost / No-Bid</div>
            <div className="mt-1 text-2xl font-bold text-slate-700">
              {kpis.lost_count} / {kpis.no_bid_count}
            </div>
          </div>
          <div className="rounded-xl border border-slate-200 bg-white p-4">
            <div className="text-xs text-slate-500">Win Rate</div>
            <div className="mt-1 text-2xl font-bold text-emerald-700">{kpis.win_rate_pct}%</div>
          </div>
        </div>
      )}

      <div className="flex flex-wrap gap-3">
        <input
          value={clientFilter}
          onChange={(e) => setClientFilter(e.target.value)}
          placeholder="Filter by client..."
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
        <select
          value={outcomeFilter}
          onChange={(e) => setOutcomeFilter(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Outcomes</option>
          <option value="WON">WON</option>
          <option value="LOST">LOST</option>
          <option value="NO_BID">NO_BID</option>
          <option value="CANCELLED">CANCELLED</option>
        </select>
      </div>

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Code & Title</th>
              <th className="px-4 py-3">Client</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Outcome Notes</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {historyQuery.data?.items.map((row) => (
              <tr key={row.id}>
                <td className="px-4 py-3">
                  <Link
                    to={`/tenders/${row.id}`}
                    className="font-mono text-xs font-semibold text-indigo-700 hover:underline"
                  >
                    {row.tender_code}
                  </Link>
                  <div className="font-medium text-slate-900">{row.title}</div>
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">{row.client_name}</td>
                <td className="px-4 py-3 text-xs font-semibold">{row.outcome ?? row.status}</td>
                <td className="px-4 py-3 text-xs text-slate-600">{row.outcome_notes || "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
