import { z } from "zod";

const API = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";
const TOKEN_KEY = "nextalent_token";

export const UserSchema = z.object({ id: z.string(), name: z.string(), email: z.string(), created_at: z.string(), updated_at: z.string() });
export type User = z.infer<typeof UserSchema>;

export const DocumentSchema = z.object({
  id: z.string(),
  case_id: z.string(),
  document_type: z.string(),
  original_name: z.string(),
  mime_type: z.string(),
  size_bytes: z.number(),
  processing_status: z.string(),
  extracted_text_preview: z.string().nullable().optional(),
  error_code: z.string().nullable().optional(),
  error_message: z.string().nullable().optional(),
  created_at: z.string(),
  updated_at: z.string(),
});
export type CaseDocument = z.infer<typeof DocumentSchema>;

export const TaskSchema = z.object({
  id: z.string(),
  plan_id: z.string(),
  template_code: z.string().nullable().optional(),
  title: z.string(),
  description: z.string(),
  phase: z.string(),
  owner_label: z.string(),
  due_date: z.string(),
  mandatory: z.boolean(),
  status: z.string(),
  selection_reason: z.string(),
  blocker_category: z.string().nullable().optional(),
  blocker_comment: z.string().nullable().optional(),
  completed_at: z.string().nullable().optional(),
  created_at: z.string(),
  updated_at: z.string(),
});
export type PlanTask = z.infer<typeof TaskSchema>;

export const PlanSchema = z.object({
  id: z.string(),
  case_id: z.string(),
  version: z.number(),
  status: z.string(),
  source_operation: z.string(),
  summary: z.string(),
  objectives: z.array(z.string()),
  based_on_case_version: z.number(),
  based_on_run_id: z.string(),
  approved_by: z.string().nullable().optional(),
  approved_at: z.string().nullable().optional(),
  rejection_reason: z.string().nullable().optional(),
  created_at: z.string(),
  tasks: z.array(TaskSchema),
});
export type Plan = z.infer<typeof PlanSchema>;

export const AgentRunSchema = z.object({
  id: z.string(),
  request_id: z.string(),
  case_id: z.string(),
  operation: z.string(),
  status: z.string(),
  semantic_key: z.string(),
  retry_of_run_id: z.string().nullable().optional(),
  workflow_name: z.string(),
  workflow_version: z.string(),
  request_payload: z.record(z.string(), z.unknown()),
  result: z.record(z.string(), z.unknown()).nullable().optional(),
  error_code: z.string().nullable().optional(),
  error_message: z.string().nullable().optional(),
  agents: z.array(z.string()),
  tool_calls_count: z.number().nullable().optional(),
  token_usage: z.record(z.string(), z.number()).nullable().optional(),
  security_status: z.string(),
  validation_status: z.string(),
  started_at: z.string(),
  completed_at: z.string().nullable().optional(),
  created_at: z.string(),
  updated_at: z.string(),
});
export type AgentRun = z.infer<typeof AgentRunSchema>;

export const QuestionSchema = z.object({
  id: z.string(),
  case_id: z.string(),
  run_id: z.string(),
  question: z.string(),
  answer: z.string().nullable().optional(),
  citations: z.array(z.string()),
  status: z.string(),
  created_at: z.string(),
  answered_at: z.string().nullable().optional(),
});
export type Question = z.infer<typeof QuestionSchema>;

export const CaseSchema = z.object({
  id: z.string(),
  employee_first_name: z.string(),
  employee_last_name: z.string(),
  employee_email: z.string(),
  job_title: z.string(),
  department: z.string(),
  location: z.string().nullable().optional(),
  preferred_language: z.string(),
  start_date: z.string(),
  duration_days: z.number(),
  status: z.string(),
  case_version: z.number(),
  created_by: z.string(),
  created_at: z.string(),
  updated_at: z.string(),
  progress: z.number(),
  documents: z.array(DocumentSchema),
  employee_profile: z.object({
    summary: z.string().nullable().optional(),
    experience_level: z.string().nullable().optional(),
    skills: z.array(z.string()),
    soft_skills: z.array(z.string()),
    gaps: z.array(z.string()),
    focus_areas: z.array(z.string()),
    warnings: z.array(z.string()),
    confidence: z.number().nullable().optional(),
    based_on_run_id: z.string().nullable().optional(),
    updated_at: z.string().nullable().optional(),
  }).nullable().optional(),
  plans: z.array(PlanSchema),
  runs: z.array(AgentRunSchema),
  questions: z.array(QuestionSchema),
});
export type OnboardingCase = z.infer<typeof CaseSchema>;

export function token() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(next: string | null) {
  if (next) localStorage.setItem(TOKEN_KEY, next);
  else localStorage.removeItem(TOKEN_KEY);
}

async function request<T>(path: string, schema: z.ZodType<T>, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  const current = token();
  if (current) headers.set("Authorization", `Bearer ${current}`);
  const res = await fetch(`${API}${path}`, { ...init, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => null);
    const message = body?.detail?.error?.message ?? body?.detail?.message ?? "Request failed";
    throw new Error(message);
  }
  return schema.parse(await res.json());
}

export async function fetchHealth() {
  const res = await fetch(`${API}/api/health`);
  if (!res.ok) throw new Error("Health check failed");
  return res.json() as Promise<{ mode: "demo" | "real"; status: string; ready: boolean; reference: unknown }>;
}

export async function login(email: string, password: string) {
  const data = await request("/api/auth/login", z.object({ access_token: z.string(), token_type: z.string(), user: UserSchema }), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  setToken(data.access_token);
  return data;
}

export async function me() {
  return request("/api/auth/me", UserSchema);
}

export async function fetchDashboard() {
  return request("/api/dashboard/summary", z.object({
    kpis: z.object({ total_cases: z.number(), awaiting_review: z.number(), active_onboardings: z.number(), average_progress: z.number() }),
    recent_cases: z.array(CaseSchema),
    recent_activity: z.array(AgentRunSchema),
    attention: z.array(z.object({ type: z.string(), case_id: z.string(), message: z.string() })),
    user: UserSchema,
    today: z.string(),
  }));
}

export async function fetchCases(search = "", status = "all", department = "all") {
  const params = new URLSearchParams({ q: search, status, department });
  return request(`/api/cases?${params}`, z.array(CaseSchema));
}

export async function createCase(payload: {
  first_name: string;
  last_name: string;
  email: string;
  job_title: string;
  department: string;
  start_date: string;
  preferred_language: string;
  location?: string;
}) {
  return request("/api/cases", CaseSchema, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(payload) });
}

export async function fetchCase(id: string) {
  return request(`/api/cases/${id}`, CaseSchema);
}

export async function uploadCv(caseId: string, file: File) {
  const form = new FormData();
  form.set("file", file);
  return request(`/api/cases/${caseId}/documents`, DocumentSchema, { method: "POST", body: form });
}

export async function generatePlan(caseId: string) {
  return request(`/api/cases/${caseId}/plans/generate`, z.object({ accepted: z.boolean(), duplicate: z.boolean(), run_id: z.string(), status: z.string() }), { method: "POST" });
}

export async function revisePlan(caseId: string, expected_plan_version: number, feedback: string) {
  return request(`/api/cases/${caseId}/plans/revise`, z.object({ accepted: z.boolean(), duplicate: z.boolean(), run_id: z.string(), status: z.string() }), {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ expected_plan_version, feedback }),
  });
}

export async function approvePlan(caseId: string, expected_plan_version: number) {
  return request(`/api/cases/${caseId}/plans/approve`, PlanSchema, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ expected_plan_version }) });
}

export async function rejectPlan(caseId: string, expected_plan_version: number, reason: string) {
  return request(`/api/cases/${caseId}/plans/reject`, PlanSchema, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ expected_plan_version, reason }) });
}

export async function completeTask(caseId: string, taskId: string, expected_plan_version: number) {
  return request(`/api/cases/${caseId}/tasks/${taskId}/complete`, z.unknown(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ expected_plan_version }) });
}

export async function blockTask(caseId: string, taskId: string, expected_plan_version: number, category: string, description: string) {
  return request(`/api/cases/${caseId}/tasks/${taskId}/block`, z.unknown(), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ expected_plan_version, category, description }) });
}

export async function generateAdaptation(caseId: string, expected_plan_version: number) {
  return request(`/api/cases/${caseId}/adaptations/generate`, z.object({ accepted: z.boolean(), duplicate: z.boolean(), run_id: z.string(), status: z.string() }), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ expected_plan_version }) });
}

export async function askQuestion(caseId: string, question: string) {
  return request(`/api/cases/${caseId}/questions`, z.object({ accepted: z.boolean(), duplicate: z.boolean(), run_id: z.string(), status: z.string() }), { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ question }) });
}

export async function fetchRuns(caseId?: string) {
  return request(`/api/agent-runs${caseId ? `?case_id=${encodeURIComponent(caseId)}` : ""}`, z.array(AgentRunSchema));
}

export async function fetchRun(runId: string) {
  return request(`/api/agent-runs/${runId}`, AgentRunSchema);
}

export async function retryRun(runId: string) {
  return request(`/api/agent-runs/${runId}/retry`, z.object({ accepted: z.boolean(), duplicate: z.boolean(), run_id: z.string(), status: z.string() }), { method: "POST" });
}

export function fullName(item: OnboardingCase) {
  return `${item.employee_first_name} ${item.employee_last_name}`;
}
