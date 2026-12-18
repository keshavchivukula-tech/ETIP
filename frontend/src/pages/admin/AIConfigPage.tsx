import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ApiClientError, apiRequest } from "../../api/client";

interface AIProviderItem {
  id: string;
  name: string;
  provider_type: string;
  base_url: string;
  api_key_masked: string;
  is_local: boolean;
  is_active: boolean;
  models: string[];
}

interface ScoringCriterion {
  code: string;
  name: string;
  weight_pct: number;
  description: string;
}

interface ScoringWeightsConfig {
  criteria: ScoringCriterion[];
  min_go_score: number;
}

export const AIConfigPage: React.FC = () => {
  const queryClient = useQueryClient();
  const [name, setName] = useState("");
  const [providerType, setProviderType] = useState("OLLAMA");
  const [baseUrl, setBaseUrl] = useState("http://ollama:11434");
  const [apiKey, setApiKey] = useState("");
  const [isLocal, setIsLocal] = useState(true);
  const [testMsg, setTestMsg] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const providersQuery = useQuery({
    queryKey: ["ai-providers"],
    queryFn: () => apiRequest<AIProviderItem[]>("/config/ai-providers"),
  });

  const weightsQuery = useQuery({
    queryKey: ["scoring-weights"],
    queryFn: () => apiRequest<ScoringWeightsConfig>("/config/scoring-weights"),
  });

  const createProvider = useMutation({
    mutationFn: () =>
      apiRequest<AIProviderItem>("/config/ai-providers", {
        method: "POST",
        body: JSON.stringify({
          name,
          provider_type: providerType,
          base_url: baseUrl,
          api_key: apiKey,
          is_local: providerType === "OLLAMA" ? true : isLocal,
          is_active: true,
        }),
      }),
    onSuccess: () => {
      setName("");
      setApiKey("");
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["ai-providers"] });
    },
    onError: (err) => {
      setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save provider.");
    },
  });

  const testProvider = useMutation({
    mutationFn: (id: string) =>
      apiRequest<{ ok: boolean; provider_name: string; discovered_models: string[]; error?: string }>(
        `/config/ai-providers/${id}/test`,
        { method: "POST" }
      ),
    onSuccess: (res) => {
      setTestMsg(
        res.ok
          ? `${res.provider_name}: Connected (${res.discovered_models.length} models found)`
          : `${res.provider_name}: Failed - ${res.error ?? "Unknown error"}`
      );
      void queryClient.invalidateQueries({ queryKey: ["ai-providers"] });
    },
  });

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-xl font-bold text-slate-900">AI Providers & System Configuration (Module 17)</h1>
        <p className="text-sm text-slate-600">
          Manage encrypted LLM endpoints (Commercial APIs & local Ollama) and configurable Bid/No-Bid weights.
        </p>
      </div>

      {/* Add Provider */}
      <form
        onSubmit={(e) => {
          e.preventDefault();
          createProvider.mutate();
        }}
        className="rounded-xl border border-slate-200 bg-white p-5 space-y-4"
      >
        <h2 className="text-sm font-semibold text-slate-800">Register AI Provider</h2>
        {errorMsg && (
          <div className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700">
            {errorMsg}
          </div>
        )}
        {testMsg && (
          <div className="rounded-lg border border-indigo-200 bg-indigo-50 px-3 py-2 text-sm text-indigo-800">
            {testMsg}
          </div>
        )}
        <div className="grid gap-4 md:grid-cols-4">
          <input
            type="text"
            required
            placeholder="Provider Name (e.g. local-ollama)"
            value={name}
            onChange={(e) => setName(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <select
            value={providerType}
            onChange={(e) => {
              const val = e.target.value;
              setProviderType(val);
              setIsLocal(val === "OLLAMA");
            }}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="OLLAMA">OLLAMA (Local)</option>
            <option value="OPENAI">OPENAI</option>
            <option value="ANTHROPIC">ANTHROPIC</option>
            <option value="GEMINI">GEMINI</option>
            <option value="OPENAI_COMPATIBLE">OPENAI_COMPATIBLE</option>
          </select>
          <input
            type="text"
            placeholder="Base URL"
            value={baseUrl}
            onChange={(e) => setBaseUrl(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
          <input
            type="password"
            placeholder="API Key (stored encrypted)"
            value={apiKey}
            onChange={(e) => setApiKey(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>
        <button
          type="submit"
          disabled={createProvider.isPending}
          className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
        >
          Save Provider
        </button>
      </form>

      {/* Providers List */}
      <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Name</th>
              <th className="px-4 py-3">Type</th>
              <th className="px-4 py-3">Residency</th>
              <th className="px-4 py-3">API Key</th>
              <th className="px-4 py-3">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {providersQuery.data?.map((p) => (
              <tr key={p.id}>
                <td className="px-4 py-3 font-medium text-slate-900">{p.name}</td>
                <td className="px-4 py-3 text-slate-600">{p.provider_type}</td>
                <td className="px-4 py-3">
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs font-medium ${
                      p.is_local ? "bg-emerald-50 text-emerald-700" : "bg-amber-50 text-amber-700"
                    }`}
                  >
                    {p.is_local ? "LOCAL_ONLY Eligible" : "Cloud External"}
                  </span>
                </td>
                <td className="px-4 py-3 font-mono text-xs text-slate-500">
                  {p.api_key_masked || "None"}
                </td>
                <td className="px-4 py-3">
                  <button
                    onClick={() => testProvider.mutate(p.id)}
                    className="rounded border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Test Connection
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* Active Bid/No-Bid Scoring Weights */}
      {weightsQuery.data && (
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-800">
              Configured Bid/No-Bid Scoring Weights
            </h2>
            <span className="text-xs font-medium text-indigo-700">
              Min Go Threshold: {weightsQuery.data.min_go_score} / 100
            </span>
          </div>
          <div className="mt-3 grid gap-3 md:grid-cols-5">
            {weightsQuery.data.criteria.map((c) => (
              <div key={c.code} className="rounded-lg border border-slate-100 bg-slate-50 p-3">
                <div className="text-xs font-semibold text-slate-700">{c.name}</div>
                <div className="mt-1 text-lg font-bold text-indigo-600">{c.weight_pct}%</div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
};
