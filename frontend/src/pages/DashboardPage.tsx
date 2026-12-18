import React from "react";
import { Link } from "react-router-dom";
import { Activity, Bot, Shield, Users } from "lucide-react";
import { useAuth } from "../auth/AuthContext";

export const DashboardPage: React.FC = () => {
  const { user, hasRole } = useAuth();

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-900">Welcome, {user?.full_name}</h1>
        <p className="mt-1 text-sm text-slate-600">
          Phase 2 · Wave 1 Foundation active. Your role permissions are enforced across API and UI.
        </p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5">
          <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
            <Shield className="h-4 w-4 text-indigo-600" />
            Active Roles
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {user?.roles.map((r) => (
              <span
                key={r}
                className="rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-medium text-indigo-700"
              >
                {r}
              </span>
            ))}
          </div>
          <p className="mt-3 text-xs text-slate-500">
            {user?.permissions.length ?? 0} granular permissions granted.
          </p>
        </div>

        {hasRole("ADMIN") && (
          <>
            <Link
              to="/admin/users"
              className="rounded-xl border border-slate-200 bg-white p-5 transition hover:border-indigo-300"
            >
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
                <Users className="h-4 w-4 text-indigo-600" />
                User & Role Management (Mod 16)
              </div>
              <p className="mt-2 text-xs text-slate-600">
                Provision internal Espirit users, assign the 6 governance roles, or deactivate accounts.
              </p>
            </Link>

            <Link
              to="/admin/ai-config"
              className="rounded-xl border border-slate-200 bg-white p-5 transition hover:border-indigo-300"
            >
              <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
                <Bot className="h-4 w-4 text-indigo-600" />
                AI Providers & Scoring Weights (Mod 17)
              </div>
              <p className="mt-2 text-xs text-slate-600">
                Configure commercial/Ollama providers, task routing, scoring weights, and tax/margin rules.
              </p>
            </Link>
          </>
        )}

        {(hasRole("ADMIN") || hasRole("MGMT_APPROVER")) && (
          <Link
            to="/admin/audit"
            className="rounded-xl border border-slate-200 bg-white p-5 transition hover:border-indigo-300"
          >
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-800">
              <Activity className="h-4 w-4 text-indigo-600" />
              Audit Logs & AI Usage (Mod 18)
            </div>
            <p className="mt-2 text-xs text-slate-600">
              Inspect immutable security audit events, token usage, and estimated AI cost telemetry.
            </p>
          </Link>
        )}
      </div>
    </div>
  );
};
