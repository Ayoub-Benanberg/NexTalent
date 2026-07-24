import { useQuery } from "@tanstack/react-query";
import { AlertTriangle, ArrowRight, BriefcaseBusiness, CheckCircle2, Clock3, Plus, TrendingUp, UsersRound } from "lucide-react";
import { Link } from "react-router-dom";
import { fetchDashboard, fullName, OnboardingCase } from "../lib/api";
import { StatusBadge } from "./CasesPage";

export function DashboardPage() {
  const dashboard = useQuery({ queryKey: ["dashboard"], queryFn: fetchDashboard });
  if (dashboard.isLoading) return <div className="page"><div className="detail-skeleton"><span /><span /><span /></div></div>;
  if (dashboard.isError || !dashboard.data) return <div className="page"><div className="state-message error-state"><AlertTriangle size={20} /><div><strong>Dashboard unavailable</strong><p>{dashboard.error?.message ?? "The API could not return dashboard data."}</p></div></div></div>;
  const data = dashboard.data;

  return (
    <div className="page">
      <div className="page-intro">
        <div><h2>Good day, {data.user.name.split(" ")[0]}</h2><p>{new Intl.DateTimeFormat("en", { weekday: "long", month: "long", day: "numeric", year: "numeric" }).format(new Date(`${data.today}T12:00:00`))}</p></div>
        <Link className="button primary-button" to="/cases/new"><Plus size={16} />Create onboarding case</Link>
      </div>

      <section className="metric-grid">
        <Metric icon={<UsersRound />} label="Total cases" value={data.kpis.total_cases} detail="All onboarding records" />
        <Metric icon={<Clock3 />} label="Awaiting review" value={data.kpis.awaiting_review} detail="Plans need HR approval" tone="amber" />
        <Metric icon={<BriefcaseBusiness />} label="Active onboardings" value={data.kpis.active_onboardings} detail="Approved plans in motion" tone="blue" />
        <Metric icon={<TrendingUp />} label="Average progress" value={`${data.kpis.average_progress}%`} detail="Across active records" tone="green" />
      </section>

      <div className="dashboard-grid">
        <section className="data-panel">
          <div className="data-toolbar"><div className="toolbar-title"><h3>Recent onboarding cases</h3><span>{data.recent_cases.length} visible</span></div><Link className="button secondary-button" to="/cases">Open cases</Link></div>
          <div className="recent-list">{data.recent_cases.map((item) => <RecentCase key={item.id} item={item} />)}</div>
        </section>
        <section className="data-panel">
          <div className="data-toolbar"><div className="toolbar-title"><h3>Attention</h3><span>{data.attention.length} items</span></div></div>
          <div className="attention-feed">{data.attention.length ? data.attention.map((item) => <Link key={`${item.case_id}-${item.type}`} to={`/cases/${item.case_id}`}><AlertTriangle size={16} /><span>{item.message}</span><ArrowRight size={15} /></Link>) : <div className="empty-state compact"><CheckCircle2 size={22} /><strong>No urgent items</strong><p>The current onboarding queue is clean.</p></div>}</div>
        </section>
      </div>

      <section className="data-panel">
        <div className="data-toolbar"><div className="toolbar-title"><h3>AI activity summary</h3><span>Latest workflow operations</span></div><Link className="button secondary-button" to="/activity">View all</Link></div>
        <div className="run-table">{data.recent_activity.map((run) => <Link to="/activity" key={run.id}><span className={`run-status-dot ${run.status.toLowerCase()}`} /><strong>{run.operation.replaceAll("_", " ")}</strong><small>{run.status}</small><small>{formatDateTime(run.created_at)}</small></Link>)}</div>
      </section>
    </div>
  );
}

function Metric({ icon, label, value, detail, tone = "neutral" }: { icon: React.ReactNode; label: string; value: number | string; detail: string; tone?: string }) {
  return <article className="metric-card"><div className={`metric-icon ${tone}`}>{icon}</div><div><span>{label}</span><strong>{value}</strong><small>{detail}</small></div></article>;
}

function RecentCase({ item }: { item: OnboardingCase }) {
  return (
    <Link className="recent-case" to={`/cases/${item.id}`}>
      <span className="employee-avatar">{initials(fullName(item))}</span>
      <span><strong>{fullName(item)}</strong><small>{item.job_title} · {item.department}</small></span>
      <StatusBadge state={item.status} />
      <span className="progress-chip">{item.progress}%</span>
      <ArrowRight size={16} />
    </Link>
  );
}

function initials(name: string) { return name.split(" ").map((part) => part[0]).join("").slice(0, 2).toUpperCase(); }
function formatDateTime(value: string) { return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(value)); }
