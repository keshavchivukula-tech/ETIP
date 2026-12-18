import React, { useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import {
  Activity,
  Bot,
  FileText,
  FolderKanban,
  LayoutDashboard,
  LogOut,
  Menu,
  ShieldCheck,
  Users,
  X,
} from "lucide-react";
import { useAuth } from "../auth/AuthContext";

export const Layout: React.FC = () => {
  const { user, logout, hasRole } = useAuth();
  const [sidebarOpen, setSidebarOpen] = useState(false);

  const navLinkClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-3 rounded-lg px-3 py-2 text-sm font-medium transition-colors ${
      isActive ? "bg-indigo-50 text-indigo-700" : "text-slate-600 hover:bg-slate-100"
    }`;

  return (
    <div className="flex min-h-screen bg-slate-50">
      {/* Mobile Sidebar Backdrop */}
      {sidebarOpen && (
        <div
          className="fixed inset-0 z-20 bg-slate-900/40 lg:hidden"
          onClick={() => setSidebarOpen(false)}
        />
      )}

      {/* Sidebar */}
      <aside
        className={`fixed inset-y-0 left-0 z-30 w-64 transform border-r border-slate-200 bg-white transition-transform lg:static lg:translate-x-0 ${
          sidebarOpen ? "translate-x-0" : "-translate-x-full"
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5">
          <Link to="/" className="flex items-center gap-2 font-bold text-slate-900">
            <ShieldCheck className="h-6 w-6 text-indigo-600" />
            <span>ETIP</span>
          </Link>
          <button className="lg:hidden" onClick={() => setSidebarOpen(false)}>
            <X className="h-5 w-5 text-slate-500" />
          </button>
        </div>

        <nav className="space-y-1 p-4">
          <NavLink to="/" end className={navLinkClass}>
            <LayoutDashboard className="h-4 w-4" />
            Dashboard
          </NavLink>
          <NavLink to="/tenders" className={navLinkClass}>
            <FileText className="h-4 w-4" />
            Tenders
          </NavLink>
          <NavLink to="/knowledge" className={navLinkClass}>
            <FolderKanban className="h-4 w-4" />
            Knowledge Repository
          </NavLink>
          {(hasRole("ADMIN") || hasRole("TENDER_MANAGER") || hasRole("MGMT_APPROVER")) && (
            <NavLink to="/reports" className={navLinkClass}>
              <Activity className="h-4 w-4" />
              History & Reports
            </NavLink>
          )}
          {(hasRole("ADMIN") || hasRole("COMMERCIAL_REVIEWER") || hasRole("MGMT_APPROVER")) && (
            <NavLink to="/rate-cards" className={navLinkClass}>
              <ShieldCheck className="h-4 w-4" />
              Rate Cards (Restricted)
            </NavLink>
          )}

          {(hasRole("ADMIN") || hasRole("MGMT_APPROVER")) && (
            <>
              <div className="px-3 pt-4 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Governance & Admin
              </div>
              {hasRole("ADMIN") && (
                <>
                  <NavLink to="/admin/users" className={navLinkClass}>
                    <Users className="h-4 w-4" />
                    Users & Roles
                  </NavLink>
                  <NavLink to="/admin/ai-config" className={navLinkClass}>
                    <Bot className="h-4 w-4" />
                    AI & System Config
                  </NavLink>
                </>
              )}
              <NavLink to="/admin/audit" className={navLinkClass}>
                <Activity className="h-4 w-4" />
                Audit & AI Telemetry
              </NavLink>
            </>
          )}
        </nav>
      </aside>

      {/* Main Content */}
      <div className="flex flex-1 flex-col">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-6">
          <div className="flex items-center gap-3">
            <button
              className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </button>
            <span className="text-sm font-medium text-slate-600">
              Espirit Tender Intelligence Platform
            </span>
          </div>

          <div className="flex items-center gap-4">
            <div className="text-right">
              <div className="text-sm font-medium text-slate-900">{user?.full_name}</div>
              <div className="text-xs text-indigo-600">{user?.roles.join(" · ")}</div>
            </div>
            <button
              onClick={() => void logout()}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-100"
            >
              <LogOut className="h-3.5 w-3.5" />
              Sign out
            </button>
          </div>
        </header>

        <main className="flex-1 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
};
