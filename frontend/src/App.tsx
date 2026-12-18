import React from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { ProtectedRoute } from "./components/ProtectedRoute";
import { DashboardPage } from "./pages/DashboardPage";
import { HistoryReportsPage } from "./pages/HistoryReportsPage";
import { KnowledgeRepoPage } from "./pages/KnowledgeRepoPage";
import { LoginPage } from "./pages/LoginPage";
import { RateCardsPage } from "./pages/RateCardsPage";
import { TenderDetailPage } from "./pages/TenderDetailPage";
import { TendersPage } from "./pages/TendersPage";
import { AIConfigPage } from "./pages/admin/AIConfigPage";
import { AuditMonitoringPage } from "./pages/admin/AuditMonitoringPage";
import { UsersPage } from "./pages/admin/UsersPage";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      refetchOnWindowFocus: false,
    },
  },
});

export const App: React.FC = () => {
  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>
        <BrowserRouter>
          <Routes>
            <Route path="/login" element={<LoginPage />} />
            <Route
              path="/"
              element={
                <ProtectedRoute>
                  <Layout />
                </ProtectedRoute>
              }
            >
              <Route index element={<DashboardPage />} />
              <Route path="tenders" element={<TendersPage />} />
              <Route path="tenders/:tenderId" element={<TenderDetailPage />} />
              <Route path="knowledge" element={<KnowledgeRepoPage />} />
              <Route
                path="reports"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN", "TENDER_MANAGER", "MGMT_APPROVER"]}>
                    <HistoryReportsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="rate-cards"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN", "COMMERCIAL_REVIEWER", "MGMT_APPROVER"]}>
                    <RateCardsPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="admin/users"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN"]}>
                    <UsersPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="admin/ai-config"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN"]}>
                    <AIConfigPage />
                  </ProtectedRoute>
                }
              />
              <Route
                path="admin/audit"
                element={
                  <ProtectedRoute allowedRoles={["ADMIN", "MGMT_APPROVER"]}>
                    <AuditMonitoringPage />
                  </ProtectedRoute>
                }
              />
            </Route>
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </BrowserRouter>
      </AuthProvider>
    </QueryClientProvider>
  );
};

export default App;
