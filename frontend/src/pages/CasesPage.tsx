import { useQuery } from "@tanstack/react-query";
import { ArrowDownUp, ArrowRight, BriefcaseBusiness, CircleAlert, ListFilter, Plus, Search } from "lucide-react";
import { useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { fetchCases, fullName, OnboardingCase } from "../lib/api";

const filters = [
  { value: "all", label: "All cases" },
  { value: "DRAFT", label: "Draft" },
  { value: "READY", label: "Ready" },
  { value: "PROCESSING", label: "Processing" },
  { value: "REVIEW", label: "Review" },
  { value: "ACTIVE", label: "Active" },
  { value: "COMPLETED", label: "Completed" },
  { value: "FAILED", label: "Failed" },
];

export function CasesPage() {
  const [params, setParams] = useSearchParams();
  const [sortNewest, setSortNewest] = useState(true);
  const query = params.get("q") ?? "";
  const status = params.get("status") ?? "all";
  const department = params.get("department") ?? "all";
  const cases = useQuery({ queryKey: ["cases", query, status, department], queryFn: () => fetchCases(query, status, department) });
  const sorted = useMemo(() => [...(cases.data ?? [])].sort((a, b) => sortNewest ? Date.parse(b.updated_at) - Date.parse(a.updated_at) : Date.parse(a.updated_at) - Date.parse(b.updated_at)), [cases.data, sortNewest]);
  const departments = useMemo(() => Array.from(new Set((cases.data ?? []).map((item) => item.department))).sort(), [cases.data]);

  function setParam(key: string, value: string) {
    const next = new URLSearchParams(params);
    value === "all" || !value ? next.delete(key) : next.set(key, value);
    setParams(next, { replace: key === "q" });
  }

  return (
    <div className="page">
      <div className="page-intro">
        <div><h2>Onboarding cases</h2><p>Create, search, review, and progress HR-owned onboarding records.</p></div>
        <Link className="button primary-button" to="/cases/new"><Plus size={16} />Create onboarding case</Link>
      </div>

      <section className="data-panel">
        <div className="data-toolbar">
          <div className="toolbar-title"><h3>All onboarding cases</h3><span>{sorted.length} results</span></div>
          <div className="toolbar-actions">
            <label className="inline-search"><Search size={16} /><input value={query} onChange={(event) => setParam("q", event.target.value)} placeholder="Search name or email..." /></label>
            <div className="select-wrap"><ListFilter size={16} /><select value={status} onChange={(event) => setParam("status", event.target.value)} aria-label="Filter cases by status">{filters.map((filter) => <option key={filter.value} value={filter.value}>{filter.label}</option>)}</select></div>
            <div className="select-wrap"><select value={department} onChange={(event) => setParam("department", event.target.value)} aria-label="Filter cases by department"><option value="all">All departments</option>{departments.map((item) => <option key={item} value={item}>{item}</option>)}</select></div>
            <button className="button secondary-button" onClick={() => setSortNewest((current) => !current)}><ArrowDownUp size={16} />{sortNewest ? "Newest" : "Oldest"}</button>
          </div>
        </div>

        {cases.isLoading && <TableSkeleton />}
        {cases.isError && <ErrorState message={cases.error.message} />}
        {!cases.isLoading && !cases.isError && sorted.length === 0 && <EmptyState />}
        {!!sorted.length && (
          <div className="table-scroll">
            <table className="case-table">
              <thead><tr><th>Employee</th><th>Position</th><th>Department</th><th>Start date</th><th>Status</th><th>Progress</th><th>Updated</th><th aria-label="Actions" /></tr></thead>
              <tbody>{sorted.map((item) => <CaseRow key={item.id} item={item} />)}</tbody>
            </table>
          </div>
        )}
      </section>
    </div>
  );
}

function CaseRow({ item }: { item: OnboardingCase }) {
  return (
    <tr>
      <td><Link className="employee-cell" to={`/cases/${item.id}`}><span className="employee-avatar">{initials(fullName(item))}</span><span><strong>{fullName(item)}</strong><small>{item.employee_email}</small></span></Link></td>
      <td><span>{item.job_title}</span><small>{item.location ?? "Remote"}</small></td>
      <td><span>{item.department}</span></td>
      <td><span>{formatDate(item.start_date)}</span></td>
      <td><StatusBadge state={item.status} /></td>
      <td><div className="progress-cell"><div><span style={{ width: `${item.progress}%` }} /></div><strong>{item.progress}%</strong></div></td>
      <td><span className="updated-time">{relativeTime(item.updated_at)}</span></td>
      <td><Link className="row-action" to={`/cases/${item.id}`} aria-label={`Open ${fullName(item)} case`}><ArrowRight size={17} /></Link></td>
    </tr>
  );
}

export function StatusBadge({ state }: { state: string }) {
  const labels: Record<string, string> = { DRAFT: "Draft", READY: "Ready", PROCESSING: "Processing", REVIEW: "Needs review", ACTIVE: "Active", COMPLETED: "Completed", FAILED: "Failed" };
  return <span className={`status-badge status-${state.toLowerCase()}`}><i />{labels[state] ?? state}</span>;
}

function initials(name: string) { return name.split(" ").map((part) => part[0]).join("").slice(0, 2).toUpperCase(); }
function formatDate(value: string) { return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", year: "numeric" }).format(new Date(`${value}T12:00:00`)); }
function relativeTime(value: string) {
  const hours = Math.max(0, Math.round((Date.now() - Date.parse(value)) / 3_600_000));
  if (hours < 1) return "Just now";
  if (hours < 24) return `${hours}h ago`;
  return `${Math.floor(hours / 24)}d ago`;
}
function TableSkeleton() { return <div className="table-skeleton">{Array.from({ length: 5 }).map((_, index) => <span key={index} />)}</div>; }
function ErrorState({ message }: { message: string }) { return <div className="state-message error-state"><CircleAlert size={20} /><div><strong>Unable to load cases</strong><p>{message}</p></div></div>; }
function EmptyState() { return <div className="empty-state"><BriefcaseBusiness size={24} /><strong>No cases found</strong><p>Create a case or adjust your filters.</p></div>; }
