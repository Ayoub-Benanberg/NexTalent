import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, RotateCcw, Sparkles, X } from "lucide-react";
import { useState } from "react";
import { AgentRun, fetchRuns, retryRun } from "../lib/api";

export function ActivityPage() {
  const [selected, setSelected] = useState<AgentRun | null>(null);
  const queryClient = useQueryClient();
  const runs = useQuery({ queryKey: ["runs"], queryFn: () => fetchRuns(), refetchInterval: 3000 });
  const retry = useMutation({ mutationFn: (runId: string) => retryRun(runId), onSuccess: () => queryClient.invalidateQueries({ queryKey: ["runs"] }) });

  return (
    <div className="page">
      <div className="page-intro"><div><h2>AI activity</h2><p>Workflow runs, status, validation, guardrail decisions, errors, and retries.</p></div></div>
      <section className="data-panel">
        <div className="data-toolbar"><div className="toolbar-title"><h3>Workflow execution history</h3><span>{runs.data?.length ?? 0} runs</span></div></div>
        {runs.isLoading && <div className="table-skeleton"><span /><span /><span /></div>}
        {runs.isError && <div className="state-message error-state"><AlertTriangle size={20} /><div><strong>Runs unavailable</strong><p>{runs.error.message}</p></div></div>}
        {!!runs.data?.length && <div className="table-scroll"><table className="activity-table"><thead><tr><th>Operation</th><th>Case</th><th>Status</th><th>Started</th><th>Workflow</th><th>Agents</th><th>Errors</th><th /></tr></thead><tbody>{runs.data.map((run) => <tr key={run.id}><td>{run.operation.replaceAll("_", " ")}</td><td><span className="case-id">{run.case_id}</span></td><td><span className={`status-badge status-${run.status.toLowerCase()}`}><i />{run.status}</span></td><td>{formatDateTime(run.created_at)}</td><td>{run.workflow_version}</td><td>{run.agents.length}</td><td>{run.error_code ?? "None"}</td><td><button className="row-action" onClick={() => setSelected(run)} aria-label="Open run details"><Sparkles size={16} /></button></td></tr>)}</tbody></table></div>}
      </section>
      {selected && <aside className="drawer"><button className="icon-button drawer-close" onClick={() => setSelected(null)} aria-label="Close details"><X size={18} /></button><h3>{selected.operation.replaceAll("_", " ")}</h3><p>{selected.id}</p><dl className="facts-grid"><div><dt>Request ID</dt><dd>{selected.request_id}</dd></div><div><dt>Status</dt><dd>{selected.status}</dd></div><div><dt>Case ID</dt><dd>{selected.case_id}</dd></div><div><dt>Workflow</dt><dd>{selected.workflow_name}</dd></div><div><dt>Version</dt><dd>{selected.workflow_version}</dd></div><div><dt>Security</dt><dd>{selected.security_status}</dd></div><div><dt>Validation</dt><dd>{selected.validation_status}</dd></div><div><dt>Tool calls</dt><dd>{selected.tool_calls_count ?? "N/A"}</dd></div></dl><div className="drawer-section"><strong>Agents involved</strong>{selected.agents.map((agent) => <span key={agent}>{agent}</span>)}</div>{selected.error_code && <div className="form-error">{selected.error_code}: {selected.error_message}</div>}<button className="button secondary-button" onClick={() => retry.mutate(selected.id)} disabled={retry.isPending || selected.status !== "FAILED"}><RotateCcw size={15} />Retry failed run</button></aside>}
    </div>
  );
}

function formatDateTime(value: string) {
  return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(value));
}
