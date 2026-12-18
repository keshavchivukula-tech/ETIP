import React, { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, Search, Upload } from "lucide-react";
import { ApiClientError, apiRequest } from "../api/client";
import { useAuth } from "../auth/AuthContext";

interface KnowledgeFile {
  id: string;
  filename: string;
  index_status: string;
  chunk_count: number;
}

interface KnowledgeItem {
  id: string;
  item_type: string;
  title: string;
  summary: string;
  domain_tags: string[];
  tech_tags: string[];
  valid_until: string | null;
  is_expired: boolean;
  is_expiring_soon: boolean;
  files: KnowledgeFile[];
}

interface ResourceProfile {
  id: string;
  display_name: string;
  role_title: string;
  grade_code: string;
  skills: string[];
  certifications: string[];
  experience_years: number;
  availability_status: string;
}

interface SearchHit {
  knowledge_item_id: string;
  item_type: string;
  title: string;
  score: number;
  excerpt: string;
  page_number: number | null;
}

export const KnowledgeRepoPage: React.FC = () => {
  const { hasRole } = useAuth();
  const queryClient = useQueryClient();
  const canEdit = hasRole("ADMIN", "TENDER_MANAGER", "DELIVERY_PM");

  const [tab, setTab] = useState<"ITEMS" | "RESOURCES" | "SEARCH">("ITEMS");
  const [itemType, setItemType] = useState("CASE_STUDY");
  const [title, setTitle] = useState("");
  const [summary, setSummary] = useState("");
  const [domainTags, setDomainTags] = useState("");
  const [techTags, setTechTags] = useState("");
  const [validUntil, setValidUntil] = useState("");
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const [resName, setResName] = useState("");
  const [resRole, setResRole] = useState("");
  const [resGrade, setResGrade] = useState("L3");
  const [resSkills, setResSkills] = useState("");

  const [searchQuery, setSearchQuery] = useState("");
  const [searchResults, setSearchResults] = useState<{ mode: string; hits: SearchHit[] } | null>(null);

  const itemsQuery = useQuery({
    queryKey: ["knowledge-items"],
    queryFn: () => apiRequest<KnowledgeItem[]>("/knowledge/items"),
  });

  const expiringQuery = useQuery({
    queryKey: ["knowledge-expiring"],
    queryFn: () => apiRequest<KnowledgeItem[]>("/knowledge/expiring?within_days=60"),
  });

  const resourcesQuery = useQuery({
    queryKey: ["knowledge-resources"],
    queryFn: () => apiRequest<ResourceProfile[]>("/knowledge/resources"),
  });

  const createItem = useMutation({
    mutationFn: () =>
      apiRequest<KnowledgeItem>("/knowledge/items", {
        method: "POST",
        body: JSON.stringify({
          item_type: itemType,
          title,
          summary,
          domain_tags: domainTags.split(",").map((s) => s.trim()).filter(Boolean),
          tech_tags: techTags.split(",").map((s) => s.trim()).filter(Boolean),
          valid_until: validUntil || null,
        }),
      }),
    onSuccess: () => {
      setTitle("");
      setSummary("");
      setDomainTags("");
      setTechTags("");
      setValidUntil("");
      setErrorMsg(null);
      void queryClient.invalidateQueries({ queryKey: ["knowledge-items"] });
      void queryClient.invalidateQueries({ queryKey: ["knowledge-expiring"] });
    },
    onError: (err) => setErrorMsg(err instanceof ApiClientError ? err.message : "Failed to save."),
  });

  const createResource = useMutation({
    mutationFn: () =>
      apiRequest<ResourceProfile>("/knowledge/resources", {
        method: "POST",
        body: JSON.stringify({
          display_name: resName,
          role_title: resRole,
          grade_code: resGrade,
          skills: resSkills.split(",").map((s) => s.trim()).filter(Boolean),
        }),
      }),
    onSuccess: () => {
      setResName("");
      setResRole("");
      setResSkills("");
      void queryClient.invalidateQueries({ queryKey: ["knowledge-resources"] });
    },
  });

  const handleFileUpload = async (itemId: string, file: File) => {
    const form = new FormData();
    form.append("file", file);
    await apiRequest(`/knowledge/items/${itemId}/files`, { method: "POST", body: form });
    void queryClient.invalidateQueries({ queryKey: ["knowledge-items"] });
  };

  const runSearch = async (e: React.FormEvent) => {
    e.preventDefault();
    const res = await apiRequest<{ mode: string; hits: SearchHit[] }>("/knowledge/search", {
      method: "POST",
      body: JSON.stringify({ query: searchQuery, limit: 10 }),
    });
    setSearchResults(res);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">Espirit Knowledge Repository (Module 7)</h1>
          <p className="text-sm text-slate-600">
            Evidence-backed company capabilities, case studies, policies/certifications, and team skill profiles.
          </p>
        </div>

        <div className="flex gap-2">
          {(["ITEMS", "RESOURCES", "SEARCH"] as const).map((t) => (
            <button
              key={t}
              onClick={() => setTab(t)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                tab === t ? "bg-indigo-600 text-white" : "border border-slate-200 bg-white text-slate-700"
              }`}
            >
              {t === "ITEMS" ? "Capabilities & Certs" : t === "RESOURCES" ? "Team Skills" : "Hybrid Search"}
            </button>
          ))}
        </div>
      </div>

      {expiringQuery.data && expiringQuery.data.length > 0 && (
        <div className="flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-800">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>
            {expiringQuery.data.length} certificate/policy item(s) expired or expiring within 60 days.
          </span>
        </div>
      )}

      {tab === "ITEMS" && (
        <div className="space-y-6">
          {canEdit && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                createItem.mutate();
              }}
              className="rounded-xl border border-slate-200 bg-white p-5 space-y-4"
            >
              <h2 className="text-sm font-semibold text-slate-800">Add Knowledge Item</h2>
              {errorMsg && (
                <div className="rounded bg-red-50 px-3 py-2 text-xs text-red-700">{errorMsg}</div>
              )}
              <div className="grid gap-3 md:grid-cols-3">
                <select
                  value={itemType}
                  onChange={(e) => setItemType(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                >
                  <option value="COMPANY_PROFILE">Company Profile</option>
                  <option value="SERVICE_CAPABILITY">Service Capability</option>
                  <option value="CASE_STUDY">Project / Case Study</option>
                  <option value="POLICY_CERT">Policy / Certification</option>
                  <option value="PAST_PROPOSAL">Past Proposal</option>
                  <option value="BOILERPLATE">Boilerplate Section</option>
                </select>
                <input
                  required
                  placeholder="Title (e.g. ISO 27001:2022 Certificate)"
                  value={title}
                  onChange={(e) => setTitle(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  type="date"
                  value={validUntil}
                  onChange={(e) => setValidUntil(e.target.value)}
                  title="Valid Until (for certs/policies)"
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <textarea
                placeholder="Structured evidence summary..."
                value={summary}
                onChange={(e) => setSummary(e.target.value)}
                rows={2}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="grid gap-3 md:grid-cols-2">
                <input
                  placeholder="Domain tags (comma-separated: Healthcare, FinTech)"
                  value={domainTags}
                  onChange={(e) => setDomainTags(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
                <input
                  placeholder="Tech tags (comma-separated: FastAPI, Kubernetes, AWS)"
                  value={techTags}
                  onChange={(e) => setTechTags(e.target.value)}
                  className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
                />
              </div>
              <button
                type="submit"
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-700"
              >
                Save Knowledge Item
              </button>
            </form>
          )}

          <div className="grid gap-4 md:grid-cols-2">
            {itemsQuery.data?.map((item) => (
              <div key={item.id} className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
                <div className="flex items-start justify-between gap-2">
                  <div>
                    <span className="rounded bg-indigo-50 px-2 py-0.5 text-[11px] font-semibold text-indigo-700">
                      {item.item_type}
                    </span>
                    <h3 className="mt-1 font-semibold text-slate-900">{item.title}</h3>
                  </div>
                  {item.is_expired && (
                    <span className="rounded-full bg-red-50 px-2 py-0.5 text-xs font-medium text-red-700">
                      Expired ({item.valid_until})
                    </span>
                  )}
                  {!item.is_expired && item.is_expiring_soon && (
                    <span className="rounded-full bg-amber-50 px-2 py-0.5 text-xs font-medium text-amber-700">
                      Expiring {item.valid_until}
                    </span>
                  )}
                </div>

                <p className="text-xs text-slate-600">{item.summary || "No summary provided."}</p>

                <div className="flex flex-wrap gap-1">
                  {[...item.domain_tags, ...item.tech_tags].map((tag) => (
                    <span key={tag} className="rounded bg-slate-100 px-2 py-0.5 text-[11px] text-slate-600">
                      {tag}
                    </span>
                  ))}
                </div>

                <div className="border-t border-slate-100 pt-2 text-xs text-slate-500 space-y-1">
                  {item.files.map((f) => (
                    <div key={f.id} className="flex justify-between">
                      <span>{f.filename}</span>
                      <span className="font-mono">{f.index_status} ({f.chunk_count} chunks)</span>
                    </div>
                  ))}
                  {canEdit && (
                    <label className="mt-1 inline-flex cursor-pointer items-center gap-1.5 font-medium text-indigo-600 hover:underline">
                      <Upload className="h-3.5 w-3.5" />
                      Attach & Index Document
                      <input
                        type="file"
                        className="hidden"
                        onChange={(e) => {
                          const f = e.target.files?.[0];
                          if (f) void handleFileUpload(item.id, f);
                        }}
                      />
                    </label>
                  )}
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {tab === "RESOURCES" && (
        <div className="space-y-4">
          {hasRole("ADMIN", "DELIVERY_PM") && (
            <form
              onSubmit={(e) => {
                e.preventDefault();
                createResource.mutate();
              }}
              className="grid gap-3 rounded-xl border border-slate-200 bg-white p-5 md:grid-cols-5"
            >
              <input
                required
                placeholder="Name"
                value={resName}
                onChange={(e) => setResName(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                required
                placeholder="Role Title"
                value={resRole}
                onChange={(e) => setResRole(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                required
                placeholder="Grade (L1-L5)"
                value={resGrade}
                onChange={(e) => setResGrade(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <input
                placeholder="Skills (comma-separated)"
                value={resSkills}
                onChange={(e) => setResSkills(e.target.value)}
                className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
              />
              <button
                type="submit"
                className="rounded-lg bg-indigo-600 px-4 py-2 text-sm font-semibold text-white"
              >
                Add Profile
              </button>
            </form>
          )}

          <div className="overflow-x-auto rounded-xl border border-slate-200 bg-white">
            <table className="min-w-full divide-y divide-slate-200 text-sm">
              <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Name</th>
                  <th className="px-4 py-3">Role & Grade</th>
                  <th className="px-4 py-3">Skills</th>
                  <th className="px-4 py-3">Availability</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {resourcesQuery.data?.map((r) => (
                  <tr key={r.id}>
                    <td className="px-4 py-3 font-medium text-slate-900">{r.display_name}</td>
                    <td className="px-4 py-3 text-slate-600">
                      {r.role_title} ({r.grade_code})
                    </td>
                    <td className="px-4 py-3 text-xs text-slate-600">{r.skills.join(", ")}</td>
                    <td className="px-4 py-3 text-xs font-medium text-emerald-700">
                      {r.availability_status}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {tab === "SEARCH" && (
        <div className="space-y-4">
          <form onSubmit={(e) => void runSearch(e)} className="flex gap-2">
            <input
              required
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search capabilities, ISO certifications, case studies..."
              className="flex-1 rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm"
            />
            <button
              type="submit"
              className="inline-flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white"
            >
              <Search className="h-4 w-4" />
              Search
            </button>
          </form>

          {searchResults && (
            <div className="space-y-3">
              <div className="text-xs text-slate-500">
                Retrieval mode: <span className="font-mono font-semibold">{searchResults.mode}</span>
              </div>
              {searchResults.hits.map((hit, idx) => (
                <div key={`${hit.knowledge_item_id}-${idx}`} className="rounded-xl border border-slate-200 bg-white p-4">
                  <div className="flex justify-between text-xs">
                    <span className="font-semibold text-indigo-700">{hit.item_type}</span>
                    <span className="font-mono text-slate-500">Score: {hit.score}</span>
                  </div>
                  <div className="mt-1 font-semibold text-slate-900">{hit.title}</div>
                  <p className="mt-1 text-xs text-slate-600">{hit.excerpt}</p>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
};
