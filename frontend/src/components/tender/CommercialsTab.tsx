import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Calculator, Plus } from "lucide-react";
import { ApiClientError, apiRequest } from "../../api/client";
import { useAuth } from "../../auth/AuthContext";

interface WBSItem {
  id?: string;
  phase_name: string;
  task_name: string;
  role_grade_code: string;
  location_tier: string;
  estimated_hours: number;
  assumptions: string;
}

interface RateCardSummary {
  id: string;
  name: string;
  currency: string;
}

interface SnapshotSummary {
  id: string;
  version_no: number;
  pricing_model: string;
  currency: string;
  total_hours: string;
  net_sell_price: string;
  tax_amount: string;
  total_bid_value: string;
  below_margin_threshold: boolean;
  total_internal_cost?: string;
  gross_margin_pct?: string;
}

export const CommercialsTab: React.FC<{ tenderId: string }> = ({ tenderId }) => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();

  const canEditWBS = hasRole("ADMIN", "DELIVERY_PM", "COMMERCIAL_REVIEWER");
  const canCalculate = hasRole("ADMIN", "COMMERCIAL_REVIEWER");
  const canViewSummary = hasRole("ADMIN", "TENDER_MANAGER", "COMMERCIAL_REVIEWER", "MGMT_APPROVER");
  const canViewRates = hasRole("ADMIN", "COMMERCIAL_REVIEWER", "MGMT_APPROVER");

  const [newTask, setNewTask] = useState<WBSItem>({
    phase_name: "Delivery",
    task_name: "",
    role_grade_code: "L3",
    location_tier: "OFFSHORE",
    estimated_hours: 40,
    assumptions: "",
  });
  const [selectedRateCardId, setSelectedRateCardId] = useState("");
  const [overheadPct, setOverheadPct] = useState(10);
  const [contingencyPct, setContingencyPct] = useState(5);
  const [discountPct, setDiscountPct] = useState(0);
  const [taxCode, setTaxCode] = useState("GST_18");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const wbsQuery = useQuery({
    queryKey: ["wbs", tenderId],
    queryFn: () => apiRequest<WBSItem[]>(`/tenders/${tenderId}/wbs`),
  });

  const rateCardsQuery = useQuery({
    queryKey: ["rate-cards"],
    queryFn: () => apiRequest<RateCardSummary[]>("/rate-cards"),
    enabled: canViewRates,
  });

  const snapshotsQuery = useQuery({
    queryKey: ["commercial-snapshots", tenderId],
    queryFn: () => apiRequest<SnapshotSummary[]>(`/tenders/${tenderId}/commercials/snapshots`),
    enabled: canViewSummary,
  });

  const saveWbsMutation = useMutation({
    mutationFn: (items: WBSItem[]) =>
      apiRequest<WBSItem[]>(`/tenders/${tenderId}/wbs`, {
        method: "PUT",
        body: JSON.stringify(items),
      }),
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["wbs", tenderId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Failed saving WBS."),
  });

  const calcMutation = useMutation({
    mutationFn: () =>
      apiRequest<SnapshotSummary>(`/tenders/${tenderId}/commercials/calculate`, {
        method: "POST",
        body: JSON.stringify({
          rate_card_id: selectedRateCardId || rateCardsQuery.data?.[0]?.id,
          overhead_pct: overheadPct,
          contingency_pct: contingencyPct,
          discount_pct: discountPct,
          tax_profile_code: taxCode,
        }),
      }),
    onSuccess: () => {
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["commercial-snapshots", tenderId] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Calculation failed."),
  });

  const handleAddWbs = (e: React.FormEvent) => {
    e.preventDefault();
    const existing = (wbsQuery.data ?? []).map((w) => ({
      phase_name: w.phase_name,
      task_name: w.task_name,
      role_grade_code: w.role_grade_code,
      location_tier: w.location_tier,
      estimated_hours: Number(w.estimated_hours),
      assumptions: w.assumptions,
    }));
    saveWbsMutation.mutate([...existing, newTask]);
    setNewTask({ ...newTask, task_name: "", assumptions: "" });
  };

  const latest = snapshotsQuery.data?.[0];

  return (
    <div className="space-y-6">
      {errorMsg && (
        <div className="rounded-lg border border-red-200 bg-red-50 px-4 py-2 text-sm text-red-700">
          {errorMsg}
        </div>
      )}

      {/* Rate-Blind WBS Effort Section */}
      <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
        <h3 className="text-sm font-semibold text-slate-800">
          Work Breakdown Structure (Effort Hours — Rate-Blind)
        </h3>
        {canEditWBS && (
          <form onSubmit={handleAddWbs} className="grid gap-2 md:grid-cols-6">
            <input
              required
              placeholder="Phase"
              value={newTask.phase_name}
              onChange={(e) => setNewTask({ ...newTask, phase_name: e.target.value })}
              className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <input
              required
              placeholder="Task Name"
              value={newTask.task_name}
              onChange={(e) => setNewTask({ ...newTask, task_name: e.target.value })}
              className="md:col-span-2 rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <input
              required
              placeholder="Grade (L1-L5)"
              value={newTask.role_grade_code}
              onChange={(e) => setNewTask({ ...newTask, role_grade_code: e.target.value })}
              className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <input
              type="number"
              min={1}
              required
              value={newTask.estimated_hours}
              onChange={(e) => setNewTask({ ...newTask, estimated_hours: Number(e.target.value) })}
              className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <button
              type="submit"
              className="inline-flex items-center justify-center gap-1 rounded bg-slate-800 px-3 py-1.5 text-xs font-semibold text-white"
            >
              <Plus className="h-3.5 w-3.5" /> Add Task
            </button>
          </form>
        )}

        <table className="min-w-full divide-y divide-slate-200 text-xs">
          <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-3 py-2">Phase</th>
              <th className="px-3 py-2">Task</th>
              <th className="px-3 py-2">Grade</th>
              <th className="px-3 py-2">Tier</th>
              <th className="px-3 py-2">Hours</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {wbsQuery.data?.map((w, idx) => (
              <tr key={w.id ?? idx}>
                <td className="px-3 py-2">{w.phase_name}</td>
                <td className="px-3 py-2 font-medium text-slate-900">{w.task_name}</td>
                <td className="px-3 py-2 font-mono">{w.role_grade_code}</td>
                <td className="px-3 py-2">{w.location_tier}</td>
                <td className="px-3 py-2 font-semibold">{w.estimated_hours}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Deterministic Pricing Controls (Commercial Reviewer Only) */}
      {canCalculate && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-4">
          <h3 className="text-sm font-semibold text-slate-800">
            Deterministic Commercial Pricing Engine
          </h3>
          <div className="grid gap-3 md:grid-cols-5">
            <select
              value={selectedRateCardId || rateCardsQuery.data?.[0]?.id || ""}
              onChange={(e) => setSelectedRateCardId(e.target.value)}
              className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              {rateCardsQuery.data?.map((rc) => (
                <option key={rc.id} value={rc.id}>
                  {rc.name} ({rc.currency})
                </option>
              ))}
            </select>
            <input
              type="number"
              value={overheadPct}
              onChange={(e) => setOverheadPct(Number(e.target.value))}
              placeholder="Overhead %"
              className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <input
              type="number"
              value={contingencyPct}
              onChange={(e) => setContingencyPct(Number(e.target.value))}
              placeholder="Contingency %"
              className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <input
              type="number"
              value={discountPct}
              onChange={(e) => setDiscountPct(Number(e.target.value))}
              placeholder="Discount %"
              className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            />
            <select
              value={taxCode}
              onChange={(e) => setTaxCode(e.target.value)}
              className="rounded border border-slate-300 px-2.5 py-1.5 text-xs"
            >
              <option value="GST_18">GST 18%</option>
              <option value="EXPORT_ZERO">Zero-Rated Export</option>
            </select>
          </div>
          <button
            onClick={() => calcMutation.mutate()}
            className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-600 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-700"
          >
            <Calculator className="h-3.5 w-3.5" /> Calculate Snapshot
          </button>
        </div>
      )}

      {/* Commercial Snapshot Summary (Role-Scoped) */}
      {canViewSummary && latest && (
        <div className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-semibold text-slate-800">
              Latest Commercial Snapshot (v{latest.version_no} · {latest.pricing_model})
            </h3>
            {latest.below_margin_threshold && (
              <span className="inline-flex items-center gap-1 rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-semibold text-red-700">
                <AlertTriangle className="h-3.5 w-3.5" /> Below Min Margin Threshold
              </span>
            )}
          </div>
          <div className="grid gap-3 md:grid-cols-4 text-xs">
            <div className="rounded bg-slate-50 p-3">
              <div className="text-slate-500">Total Hours</div>
              <div className="text-base font-bold text-slate-900">{latest.total_hours}</div>
            </div>
            <div className="rounded bg-slate-50 p-3">
              <div className="text-slate-500">Net Bid (Excl. Tax)</div>
              <div className="text-base font-bold text-slate-900">
                {latest.currency} {latest.net_sell_price}
              </div>
            </div>
            <div className="rounded bg-slate-50 p-3">
              <div className="text-slate-500">Total Bid (Incl. Tax)</div>
              <div className="text-base font-bold text-indigo-700">
                {latest.currency} {latest.total_bid_value}
              </div>
            </div>
            {latest.gross_margin_pct !== undefined && (
              <div className="rounded bg-slate-50 p-3">
                <div className="text-slate-500">Gross Margin (Restricted)</div>
                <div className="text-base font-bold text-emerald-700">
                  {latest.gross_margin_pct}% (Cost: {latest.total_internal_cost})
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
};
