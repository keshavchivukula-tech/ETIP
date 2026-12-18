import React, { useState } from "react";
import { Link } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiClientError, apiRequest } from "../api/client";
import { useAuth } from "../auth/AuthContext";

interface TenderItem {
  id: string;
  tender_code: string;
  title: string;
  client_name: string;
  solicitation_type: string;
  status: string;
  ai_policy: string;
  currency: string;
  pricing_model: string;
  submission_deadline: string | null;
  documents: { id: string }[];
}

export const TendersPage: React.FC = () => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const canCreate = hasRole("ADMIN", "TENDER_MANAGER");

  const [tenderCode, setTenderCode] = useState("");
  const [title, setTitle] = useState("");
  const [clientName, setClientName] = useState("");
  const [aiPolicy, setAiPolicy] = useState<"LOCAL_ONLY" | "COMMERCIAL_ALLOWED">("LOCAL_ONLY");
  const [currency, setCurrency] = useState("INR");
  const [pricingModel, setPricingModel] = useState("FIXED_PRICE");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const tendersQuery = useQuery({
    queryKey: ["tenders"],
    queryFn: () => apiRequest<TenderItem[]>("/tenders"),
  });

  const createMutation = useMutation({
    mutationFn: () =>
      apiRequest<TenderItem>("/tenders", {
        method: "POST",
        body: JSON.stringify({
          tender_code: tenderCode,
          title,
          client_name: clientName,
          ai_policy: aiPolicy,
          currency,
          pricing_model: pricingModel,
        }),
      }),
    onSuccess: () => {
      setTenderCode("");
      setTitle("");
      setClientName("");
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["tenders"] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to create."),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Tender & Opportunity Management (Module 2)</h1>
        <p className="text-sm text-slate-600">
          Track RFPs, RFQs, and tenders from manual document intake through human-approved submission.
        </p>
      </div>

      {canCreate && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createMutation.mutate();
          }}
          className="rounded-xl border border-slate-200 bg-white p-5 space-y-4"
        >
          <h2 className="text-sm font-semibold text-slate-800">Register New Opportunity</h2>
          {errorMsg && (
            <div className="rounded bg-red-50 px-3 py-2 text-xs text-red-700">{errorMsg}</div>
          )}
          <div className="grid gap-3 md:grid-cols-3">
            <input
              required
              placeholder="Tender Code (e.g. RFP-2026-015)"
              value={tenderCode}
              onChange={(e) => setTenderCode(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Tender Title"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
            <input
              required
              placeholder="Client Organization"
              value={clientName}
              onChange={(e) => setClientName(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div className="grid gap-3 md:grid-cols-4">
            <select
              value={aiPolicy}
              onChange={(e) => setAiPolicy(e.target.value as "LOCAL_ONLY" | "COMMERCIAL_ALLOWED")}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="LOCAL_ONLY">AI Policy: LOCAL_ONLY (Strict NDA)</option>
              <option value="COMMERCIAL_ALLOWED">AI Policy: COMMERCIAL_ALLOWED</option>
            </select>
            <select
              value={currency}
              onChange={(e) => setCurrency(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="INR">INR</option>
              <option value="USD">USD</option>
              <option value="EUR">EUR</option>
              <option value="GBP">GBP</option>
            </select>
            <select
              value={pricingModel}
              onChange={(e) => setPricingModel(e.target.value)}
              className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="FIXED_PRICE">Fixed Price</option>
              <option value="T_AND_M">Time & Materials</option>
              <option value="MILESTONE">Milestone</option>
              <option value="BOQ">BoQ Unit Rate</option>
            </select>
            <button
              type="submit"
              disabled={createMutation.isPending}
              className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
            >
              Create Tender
            </button>
          </div>
        </form>
      )}

      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Code & Title</th>
              <th className="px-4 py-3">Client</th>
              <th className="px-4 py-3">Stage</th>
              <th className="px-4 py-3">AI Policy</th>
              <th className="px-4 py-3">Docs</th>
              <th className="px-4 py-3">Open</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {tendersQuery.data?.map((t) => (
              <tr key={t.id}>
                <td className="px-4 py-3">
                  <div className="font-mono text-xs text-indigo-700">{t.tender_code}</div>
                  <div className="font-medium text-slate-900">{t.title}</div>
                </td>
                <td className="px-4 py-3 text-slate-600">{t.client_name}</td>
                <td className="px-4 py-3">
                  <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-semibold text-slate-700">
                    {t.status}
                  </span>
                </td>
                <td className="px-4 py-3 text-xs font-medium">
                  <span
                    className={`rounded px-2 py-0.5 ${
                      t.ai_policy === "LOCAL_ONLY"
                        ? "bg-emerald-50 text-emerald-700"
                        : "bg-amber-50 text-amber-700"
                    }`}
                  >
                    {t.ai_policy}
                  </span>
                </td>
                <td className="px-4 py-3 text-xs text-slate-600">{t.documents.length}</td>
                <td className="px-4 py-3">
                  <Link
                    to={`/tenders/${t.id}`}
                    className="rounded border border-indigo-200 px-2.5 py-1 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                  >
                    Workspace
                  </Link>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};
