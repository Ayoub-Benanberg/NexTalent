import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Activity, BriefcaseBusiness, Command, Home, LogOut, Menu, Search, X } from "lucide-react";
import { FormEvent, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import { fetchHealth, setToken, User } from "../lib/api";

const pageCopy: Record<string, { eyebrow: string; title: string }> = {
  "/dashboard": { eyebrow: "Overview", title: "HR command center" },
  "/cases/new": { eyebrow: "Onboarding", title: "Create case" },
  "/cases": { eyebrow: "Onboarding", title: "Cases" },
  "/activity": { eyebrow: "AI Activity", title: "Workflow runs" },
};

export function AppShell({ user }: { user?: User }) {
  const health = useQuery({ queryKey: ["health"], queryFn: fetchHealth, refetchInterval: 30_000, retry: 1 });
  const [mobileOpen, setMobileOpen] = useState(false);
  const [search, setSearch] = useState("");
  const location = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const activePath = Object.keys(pageCopy).find((path) => location.pathname.startsWith(path)) ?? "/dashboard";
  const copy = pageCopy[activePath];

  function submitSearch(event: FormEvent) {
    event.preventDefault();
    const query = search.trim();
    navigate(query ? `/cases?q=${encodeURIComponent(query)}` : "/cases");
  }

  function logout() {
    setToken(null);
    queryClient.clear();
    navigate("/login", { replace: true });
  }

  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobileOpen ? "is-open" : ""}`}>
        <div className="brand">
          <div className="brand-mark" aria-hidden="true"><Command size={20} strokeWidth={2.4} /></div>
          <div className="brand-name"><strong>NexTalent</strong><span>Adaptive onboarding</span></div>
          <button className="icon-button close-menu" onClick={() => setMobileOpen(false)} aria-label="Close navigation"><X size={18} /></button>
        </div>

        <div className="nav-section">
          <span className="nav-label">Workspace</span>
          <nav className="primary-nav" aria-label="Primary navigation">
            <NavLink to="/dashboard" onClick={() => setMobileOpen(false)}><Home size={18} /><span>Overview</span></NavLink>
            <NavLink to="/cases" onClick={() => setMobileOpen(false)}><BriefcaseBusiness size={18} /><span>Onboarding Cases</span></NavLink>
            <NavLink to="/activity" onClick={() => setMobileOpen(false)}><Activity size={18} /><span>AI Activity</span></NavLink>
          </nav>
        </div>

        <div className="sidebar-spacer" />
        <div className="environment">
          <div className="environment-row">
            <span className={`health-dot ${health.data?.ready ? "healthy" : "unhealthy"}`} />
            <div><strong>{health.data?.ready ? "API ready" : "API unavailable"}</strong><span>{health.data?.mode === "real" ? "Workflow mode" : "Local demo mode"}</span></div>
          </div>
          <NavLink to="/activity" className="environment-link">View workflow runs</NavLink>
        </div>
        <div className="profile-button">
          <span className="avatar">{initials(user?.name ?? "HR")}</span>
          <span><strong>{user?.name ?? "HR Admin"}</strong><small>{user?.email ?? "Signed in"}</small></span>
          <button className="logout-button" onClick={logout} aria-label="Logout"><LogOut size={15} /></button>
        </div>
      </aside>

      {mobileOpen && <button className="sidebar-scrim" onClick={() => setMobileOpen(false)} aria-label="Close navigation" />}

      <div className="app-content">
        <header className="app-header">
          <button className="icon-button menu-button" onClick={() => setMobileOpen(true)} aria-label="Open navigation"><Menu size={20} /></button>
          <div className="page-heading"><span>{copy.eyebrow}</span><h1>{copy.title}</h1></div>
          <form className="global-search" onSubmit={submitSearch}>
            <Search size={17} />
            <input value={search} onChange={(event) => setSearch(event.target.value)} aria-label="Search onboarding cases" placeholder="Search employees, email, roles..." />
            <kbd>Enter</kbd>
          </form>
        </header>
        <main className="main-content"><Outlet /></main>
      </div>
    </div>
  );
}

function initials(name: string) {
  return name.split(" ").map((part) => part[0]).join("").slice(0, 2).toUpperCase();
}
