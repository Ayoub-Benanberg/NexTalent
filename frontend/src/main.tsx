import React from "react";
import { createRoot } from "react-dom/client";
import { QueryClient, QueryClientProvider, useQuery } from "@tanstack/react-query";
import { BrowserRouter, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { AppShell } from "./components/AppShell";
import { ActivityPage } from "./pages/ActivityPage";
import { CaseDetailPage } from "./pages/CaseDetailPage";
import { CaseNewPage } from "./pages/CaseNewPage";
import { CasesPage } from "./pages/CasesPage";
import { DashboardPage } from "./pages/DashboardPage";
import { LoginPage } from "./pages/LoginPage";
import { me, token } from "./lib/api";
import "./styles.css";

const queryClient = new QueryClient({
  defaultOptions: { queries: { staleTime: 10_000, refetchOnWindowFocus: false, retry: 1 } },
});

function Protected() {
  const location = useLocation();
  const enabled = Boolean(token());
  const user = useQuery({ queryKey: ["me"], queryFn: me, enabled });
  if (!enabled) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  if (user.isLoading) return <div className="auth-loading">Preparing NexTalent...</div>;
  if (user.isError) return <Navigate to="/login" replace state={{ from: location.pathname }} />;
  return <AppShell user={user.data} />;
}

createRoot(document.getElementById("root")!).render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <BrowserRouter>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route element={<Protected />}>
            <Route path="/" element={<Navigate to="/dashboard" replace />} />
            <Route path="/dashboard" element={<DashboardPage />} />
            <Route path="/cases" element={<CasesPage />} />
            <Route path="/cases/new" element={<CaseNewPage />} />
            <Route path="/cases/:id" element={<CaseDetailPage />} />
            <Route path="/activity" element={<ActivityPage />} />
            <Route path="*" element={<Navigate to="/dashboard" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </QueryClientProvider>
  </React.StrictMode>,
);
