import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ArrowLeft, Bot, CalendarDays, Check, CircleAlert, FileText, Loader2, MapPin, MessageSquare, Play, RotateCcw, Send, ShieldCheck, Sparkles } from "lucide-react";
import { FormEvent, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { approvePlan, askQuestion, blockTask, completeTask, fetchCase, fullName, generateAdaptation, generatePlan, OnboardingCase, Plan, PlanTask, rejectPlan, revisePlan } from "../lib/api";
import { StatusBadge } from "./CasesPage";

type Tab = "overview" | "plan" | "assistant" | "activity";

export function CaseDetailPage() {
  const { id = "" } = useParams();
  const [tab, setTab] = useState<Tab>("overview");
  const [feedback, setFeedback] = useState("");
  const [question, setQuestion] = useState("");
  const [blockerTask, setBlockerTask] = useState<string | null>(null);
  const queryClient = useQueryClient();
  const detail = useQuery({ queryKey: ["case", id], queryFn: () => fetchCase(id), refetchInterval: (query) => query.state.data?.runs.some((run) => run.status === "RUNNING") ? 2000 : false });
  const refresh = () => queryClient.invalidateQueries({ queryKey: ["case", id] });
  const currentPlan = detail.data?.plans[0];
  const planVersion = currentPlan?.version ?? 0;

  const generate = useMutation({ mutationFn: () => generatePlan(id), onSuccess: refresh });
  const approve = useMutation({ mutationFn: () => approvePlan(id, planVersion), onSuccess: refresh });
  const reject = useMutation({ mutationFn: () => rejectPlan(id, planVersion, "Rejected by HR for revision."), onSuccess: refresh });
  const revise = useMutation({ mutationFn: () => revisePlan(id, planVersion, feedback), onSuccess: () => { setFeedback(""); refresh(); } });
  const adapt = useMutation({ mutationFn: () => generateAdaptation(id, planVersion), onSuccess: refresh });
  const ask = useMutation({ mutationFn: () => askQuestion(id, question), onSuccess: () => { setQuestion(""); refresh(); } });
  const complete = useMutation({ mutationFn: (taskId: string) => completeTask(id, taskId, planVersion), onSuccess: refresh });
  const block = useMutation({ mutationFn: (taskId: string) => blockTask(id, taskId, planVersion, "OTHER", "Blocked by HR during demo review."), onSuccess: () => { setBlockerTask(null); refresh(); } });

  if (detail.isLoading) return <div className="page"><div className="detail-skeleton"><span /><span /><span /></div></div>;
  if (detail.isError || !detail.data) return <div className="page"><div className="state-message error-state"><CircleAlert size={20} /><div><strong>Case unavailable</strong><p>{detail.error?.message ?? "This onboarding case could not be loaded."}</p></div></div></div>;
  const item = detail.data;

  return (
    <div className="page case-detail">
      <div className="detail-nav"><Link to="/cases"><ArrowLeft size={17} />Back to cases</Link><span>{item.id}</span></div>
      <section className="case-header">
        <div className="case-person">
          <span className="employee-avatar large">{initials(fullName(item))}</span>
          <div><div className="case-title-line"><h2>{fullName(item)}</h2><StatusBadge state={item.status} /></div><p>{item.job_title} · {item.department}</p><div className="person-meta"><span><MapPin size={14} />{item.location ?? "Remote"}</span><span><CalendarDays size={14} />Starts {formatDate(item.start_date)}</span><span><FileText size={14} />Version {item.case_version}</span></div></div>
        </div>
        <div className="case-header-actions"><PrimaryAction item={item} plan={currentPlan} loading={generate.isPending || approve.isPending} onGenerate={() => generate.mutate()} onApprove={() => window.confirm("Approve this plan and activate onboarding?") && approve.mutate()} /></div>
      </section>

      {(generate.data || revise.data || adapt.data || ask.data) && <div className="toast-notice success"><Sparkles size={18} /><div><strong>AI run accepted</strong><p>The workflow run is visible in the Activity tab and will update this case.</p></div></div>}
      {(generate.error || approve.error || revise.error || adapt.error || ask.error) && <div className="toast-notice failure"><AlertTriangle size={18} /><div><strong>Action failed</strong><p>{(generate.error || approve.error || revise.error || adapt.error || ask.error)?.message}</p></div></div>}

      <section className="case-overview-strip">
        <div><span>Overall progress</span><strong>{item.progress}%</strong><div className="overview-progress"><span style={{ width: `${item.progress}%` }} /></div></div>
        <div><span>Plan version</span><strong>{currentPlan ? `v${currentPlan.version}` : "None"}</strong><small>{currentPlan?.status ?? "Not generated"}</small></div>
        <div><span>Documents</span><strong>{item.documents.length}</strong><small>{item.documents[0]?.processing_status ?? "CV missing"}</small></div>
        <div><span>Last updated</span><strong>{formatDateTime(item.updated_at)}</strong><small>Case timeline</small></div>
      </section>

      <div className="tabs" role="tablist">
        {(["overview", "plan", "assistant", "activity"] as Tab[]).map((next) => <button key={next} className={tab === next ? "active" : ""} onClick={() => setTab(next)}>{label(next)}</button>)}
      </div>
      {tab === "overview" && <OverviewTab item={item} />}
      {tab === "plan" && <PlanTab item={item} plan={currentPlan} onGenerate={() => generate.mutate()} onApprove={() => approve.mutate()} onReject={() => reject.mutate()} onRevise={(event) => { event.preventDefault(); revise.mutate(); }} feedback={feedback} setFeedback={setFeedback} onComplete={(taskId) => complete.mutate(taskId)} onBlock={(taskId) => setBlockerTask(taskId)} onAdapt={() => adapt.mutate()} loading={generate.isPending || revise.isPending || adapt.isPending || complete.isPending || block.isPending} />}
      {tab === "assistant" && <AssistantTab item={item} question={question} setQuestion={setQuestion} onAsk={(event) => { event.preventDefault(); ask.mutate(); }} loading={ask.isPending} />}
      {tab === "activity" && <ActivityTab item={item} />}
      {blockerTask && <div className="modal-backdrop"><div className="modal-card"><h3>Report blocker</h3><p>Category defaults to Other for the demo flow. The backend stores the blocker against the exact plan version.</p><div className="form-actions"><button className="button secondary-button" onClick={() => setBlockerTask(null)}>Cancel</button><button className="button primary-button" onClick={() => block.mutate(blockerTask)}>Save blocker</button></div></div></div>}
    </div>
  );
}

function PrimaryAction({ item, plan, loading, onGenerate, onApprove }: { item: OnboardingCase; plan?: Plan; loading: boolean; onGenerate: () => void; onApprove: () => void }) {
  if (!plan) return <button className="button primary-button" onClick={onGenerate} disabled={loading || item.status === "DRAFT" || item.status === "PROCESSING"}><Play size={16} />Generate 30-day plan</button>;
  if (plan.status === "UNDER_REVIEW") return <button className="button primary-button" onClick={onApprove} disabled={loading}><Check size={16} />Approve plan</button>;
  return <Link className="button secondary-button" to="/activity"><Sparkles size={16} />View AI activity</Link>;
}

function OverviewTab({ item }: { item: OnboardingCase }) {
  const profile = item.employee_profile;
  return <div className="case-detail-grid"><section className="content-panel"><div className="section-heading"><div><h3>Employee profile</h3><p>{item.employee_email} · {item.preferred_language}</p></div></div><dl className="facts-grid"><div><dt>Role</dt><dd>{item.job_title}</dd></div><div><dt>Department</dt><dd>{item.department}</dd></div><div><dt>Location</dt><dd>{item.location ?? "Remote"}</dd></div><div><dt>Created</dt><dd>{formatDateTime(item.created_at)}</dd></div></dl></section><section className="content-panel"><div className="section-heading"><div><h3>Documents</h3><p>CV processing status and metadata.</p></div></div>{item.documents.length ? item.documents.map((doc) => <div className="document-row" key={doc.id}><FileText size={18} /><span><strong>{doc.original_name}</strong><small>{doc.processing_status} · {(doc.size_bytes / 1024).toFixed(1)} KB</small></span></div>) : <div className="empty-state compact"><FileText size={22} /><strong>CV missing</strong><p>Upload a CV from the create-case flow.</p></div>}</section><section className="content-panel wide-panel"><div className="section-heading"><div><h3>AI-extracted employee profile</h3><p>Generated only after profile analysis and plan generation.</p></div></div>{profile ? <><p className="profile-summary">{profile.summary}</p><ChipGroup title="Skills" values={profile.skills} /><ChipGroup title="Gaps" values={profile.gaps} /><ChipGroup title="Focus areas" values={profile.focus_areas} /></> : <div className="empty-state compact"><Sparkles size={22} /><strong>No AI profile yet</strong><p>Generate a plan after the CV is processed.</p></div>}</section></div>;
}

function PlanTab({ item, plan, onGenerate, onApprove, onReject, onRevise, feedback, setFeedback, onComplete, onBlock, onAdapt, loading }: { item: OnboardingCase; plan?: Plan; onGenerate: () => void; onApprove: () => void; onReject: () => void; onRevise: (event: FormEvent) => void; feedback: string; setFeedback: (value: string) => void; onComplete: (taskId: string) => void; onBlock: (taskId: string) => void; onAdapt: () => void; loading: boolean }) {
  if (!plan) return <section className="content-panel plan-panel"><div className="empty-state"><Sparkles size={26} /><strong>No plan generated yet</strong><p>CV readiness: {item.documents.some((doc) => doc.processing_status === "PROCESSED") ? "Ready" : "Missing processed CV"}</p><button className="button primary-button" onClick={onGenerate} disabled={loading || !item.documents.some((doc) => doc.processing_status === "PROCESSED")}><Play size={16} />Generate 30-day plan</button></div></section>;
  const grouped = groupTasks(plan.tasks);
  const blocked = plan.tasks.some((task) => task.status === "BLOCKED");
  return <section className="content-panel plan-panel"><div className="section-heading"><div><h3>30-day plan v{plan.version}</h3><p>{plan.summary}</p></div><span className={`subtle-badge status-${plan.status.toLowerCase()}`}>{plan.status.replaceAll("_", " ")}</span></div><div className="plan-actions">{plan.status === "UNDER_REVIEW" && <><button className="button primary-button" onClick={onApprove} disabled={loading}><Check size={15} />Approve plan</button><button className="button secondary-button" onClick={onReject} disabled={loading}>Reject plan</button></>}{blocked && <button className="button secondary-button" onClick={onAdapt} disabled={loading}><RotateCcw size={15} />Generate adaptation</button>}</div><form className="revision-box" onSubmit={onRevise}><textarea value={feedback} onChange={(event) => setFeedback(event.target.value)} placeholder="Move architecture training to Week 2 and add a payroll introduction." /><button className="button secondary-button" disabled={loading || feedback.length < 8}>Request changes</button></form>{Object.entries(grouped).map(([phase, tasks]) => <div className="phase-group" key={phase}><h4>{phase}</h4><div className="task-list">{tasks.map((task) => <TaskRow key={task.id} task={task} active={plan.status === "ACTIVE"} onComplete={onComplete} onBlock={onBlock} loading={loading} />)}</div></div>)}</section>;
}

function TaskRow({ task, active, onComplete, onBlock, loading }: { task: PlanTask; active: boolean; onComplete: (id: string) => void; onBlock: (id: string) => void; loading: boolean }) {
  return <div className={`task-row task-${task.status.toLowerCase()}`}><span className="task-check">{task.status === "COMPLETED" ? <Check size={16} /> : task.mandatory ? "!" : ""}</span><div className="task-copy"><strong>{task.title}</strong><span><span>{task.owner_label}</span><i /><span>{formatDate(task.due_date)}</span></span><small>{task.selection_reason}</small></div><span className="risk risk-low">{task.mandatory ? "Mandatory" : "Optional"}</span><span className={`task-state ${task.status.toLowerCase()}`}>{task.status}</span>{active && task.status === "TODO" && <div className="task-buttons"><button className="mini-button" onClick={() => onComplete(task.id)} disabled={loading}>Complete</button><button className="mini-button" onClick={() => onBlock(task.id)} disabled={loading}>Block</button></div>}</div>;
}

function AssistantTab({ item, question, setQuestion, onAsk, loading }: { item: OnboardingCase; question: string; setQuestion: (value: string) => void; onAsk: (event: FormEvent) => void; loading: boolean }) {
  const suggestions = [
    "Quelles competences du CV justifient les taches de securite et d'acces ?",
    "Quelle politique soutient la formation securite avant les acces techniques ?",
    "Quelles actions RH sont recommandees pour cet employe ?",
  ];
  return <section className="content-panel assistant-panel"><div className="section-heading"><div><h3>Case AI assistant</h3><p>Grounded only in {fullName(item)}'s case, profile, documents, plan, and policy context.</p></div><Bot size={18} /></div><div className="chat-list">{item.questions.length ? item.questions.slice().reverse().map((msg) => <div key={msg.id} className="chat-pair"><p className="chat-user">{msg.question}</p><p className={`chat-assistant ${msg.status === "FAILED" ? "failed" : ""}`}>{msg.status === "FAILED" ? "The RAG workflow could not answer this question. Check the Activity page for the workflow error, then retry when the workflow endpoint is reachable." : msg.answer ?? "Working on a grounded answer..."}</p>{msg.citations.length > 0 && <small>{msg.citations.join(" · ")}</small>}</div>) : <div className="empty-state compact"><MessageSquare size={22} /><strong>No questions yet</strong><p>Ask about this employee, their plan, documents, or progress.</p></div>}</div><div className="suggestions">{suggestions.map((item) => <button key={item} onClick={() => setQuestion(item)}>{item}</button>)}</div><form className="assistant-input" onSubmit={onAsk}><input value={question} onChange={(event) => setQuestion(event.target.value)} placeholder="Posez une question sur cet employe, son CV, son plan ou les politiques..." /><button className="button primary-button" disabled={loading || question.length < 3}>{loading ? <Loader2 size={15} className="spinning" /> : <Send size={15} />}Send</button></form></section>;
}

function ActivityTab({ item }: { item: OnboardingCase }) {
  return <section className="content-panel"><div className="section-heading"><div><h3>Case activity</h3><p>Workflow executions, validation status, errors, and retry context.</p></div><ShieldCheck size={18} /></div><div className="activity-run-list">{item.runs.map((run) => <div key={run.id} className="activity-run"><span className={`run-status-dot ${run.status.toLowerCase()}`} /><div><strong>{run.operation.replaceAll("_", " ")}</strong><small>{run.workflow_name} · {run.workflow_version}</small></div><span>{run.status}</span><small>{formatDateTime(run.created_at)}</small></div>)}</div></section>;
}

function ChipGroup({ title, values }: { title: string; values: string[] }) { return <div className="chip-group"><strong>{title}</strong><div>{values.map((value) => <span key={value}>{value}</span>)}</div></div>; }
function groupTasks(tasks: PlanTask[]) { return tasks.reduce<Record<string, PlanTask[]>>((acc, task) => ({ ...acc, [task.phase]: [...(acc[task.phase] ?? []), task] }), {}); }
function initials(name: string) { return name.split(" ").map((part) => part[0]).join("").slice(0, 2).toUpperCase(); }
function label(tab: Tab) { return ({ overview: "Overview", plan: "Onboarding Plan", assistant: "AI Assistant", activity: "Activity" })[tab]; }
function formatDate(value: string) { return new Intl.DateTimeFormat("en", { month: "short", day: "numeric" }).format(new Date(`${value}T12:00:00`)); }
function formatDateTime(value: string) { return new Intl.DateTimeFormat("en", { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" }).format(new Date(value)); }
