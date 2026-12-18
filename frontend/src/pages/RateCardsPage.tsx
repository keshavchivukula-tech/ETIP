import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { apiRequest } from "../api/client";
import { useAuth } from "../auth/AuthContext";

interface RateCard {
  id: string;
  name: string;
  currency: string;
  items: {
    id: string;
    role_grade_code: string;
    location_tier: string;
    hourly_cost_rate: string;
    hourly_bill_rate: string;
  }[];
}

export const RateCardsPage: React.FC = () => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const canEdit = hasRole("ADMIN", "COMMERCIAL_REVIEWER");

  const [name, setName] = useState("Espirit FY26 Standard INR");
  const [currency, setCurrency] = useState("INR");
  const [grade, setGrade] = useState("L3");
  const [costRate, setCostRate] = useState(1800);
  const [billRate, setBillRate] = useState(3200);

  const cardsQuery = useQuery({
    queryKey: ["rate-cards"],
    queryFn: () => apiRequest<RateCard[]>("/rate-cards"),
  });

  const createCard = useMutation({
    mutationFn: () =>
      apiRequest("/rate-cards", {
        method: "POST",
        body: JSON.stringify({
          name,
          currency,
          items: [
            {
              role_grade_code: grade,
              location_tier: "OFFSHORE",
              hourly_cost_rate: costRate,
              hourly_bill_rate: billRate,
            },
          ],
        }),
      }),
    onSuccess: () => void queryClient.invalidateQueries({ queryKey: ["rate-cards"] }),
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">Confidential Rate Cards (Module 12)</h1>
        <p className="text-sm text-slate-600">
          Restricted to Administrator, Commercial Reviewer, and Management Approver roles.
        </p>
      </div>

      {canEdit && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            createCard.mutate();
          }}
          className="grid gap-3 rounded-xl border border-slate-200 bg-white p-5 md:grid-cols-6"
        >
          <input
            required
            value={name}
            onChange={(e) => setName(e.target.value)}
            placeholder="Rate Card Name"
            className="md:col-span-2 rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            required
            value={currency}
            onChange={(e) => setCurrency(e.target.value)}
            placeholder="Currency"
            className="rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            required
            value={grade}
            onChange={(e) => setGrade(e.target.value)}
            placeholder="Grade (L3)"
            className="rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="number"
            value={costRate}
            onChange={(e) => setCostRate(Number(e.target.value))}
            placeholder="Cost/hr"
            className="rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="number"
            value={billRate}
            onChange={(e) => setBillRate(Number(e.target.value))}
            placeholder="Bill/hr"
            className="rounded border border-slate-300 px-3 py-2 text-sm"
          />
          <button
            type="submit"
            className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"
          >
            Create Card
          </button>
        </form>
      )}

      <div className="space-y-4">
        {cardsQuery.data?.map((rc) => (
          <div key={rc.id} className="rounded-xl border border-slate-200 bg-white p-5">
            <div className="font-semibold text-slate-900">
              {rc.name} ({rc.currency})
            </div>
            <div className="mt-2 grid gap-2 md:grid-cols-4 text-xs">
              {rc.items.map((item) => (
                <div key={item.id} className="rounded bg-slate-50 p-2.5">
                  <div className="font-mono font-semibold">
                    {item.role_grade_code} · {item.location_tier}
                  </div>
                  <div className="text-slate-600">
                    Cost: {item.hourly_cost_rate} | Bill: {item.hourly_bill_rate}
                  </div>
                </div>
              ))}
            </div>
          </div>
        ))}
      </div>
    </div>
  );
};
