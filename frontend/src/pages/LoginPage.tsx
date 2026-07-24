import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Eye, EyeOff, LockKeyhole, Mail, Sparkles } from "lucide-react";
import { FormEvent, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { login } from "../lib/api";

export function LoginPage() {
  const [email, setEmail] = useState("hr@nextalent.local");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [remember, setRemember] = useState(true);
  const navigate = useNavigate();
  const location = useLocation();
  const queryClient = useQueryClient();
  const mutation = useMutation({
    mutationFn: () => login(email, password),
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: ["me"] });
      navigate((location.state as { from?: string } | null)?.from ?? "/dashboard", { replace: true });
    },
  });

  function submit(event: FormEvent) {
    event.preventDefault();
    if (!email || !password) return;
    mutation.mutate();
  }

  return (
    <main className="login-page">
      <section className="login-brand-panel">
        <div className="login-brand-lockup"><span><Sparkles size={22} /></span><strong>NexTalent</strong></div>
        <div>
          <p className="eyebrow">Adaptive AI Onboarding Assistant</p>
          <h1>Turn every new hire into a guided, reviewable onboarding case.</h1>
          <p>Human-approved plans, AI workflow visibility, grounded case answers, and clear task progress for HR teams.</p>
        </div>
        <div className="login-proof">
          <span>Profile analysis</span>
          <span>30-day plans</span>
          <span>Workflow audit</span>
        </div>
      </section>
      <section className="login-form-panel" aria-label="Login">
        <form className="login-card" onSubmit={submit}>
          <div><p className="eyebrow">HR Admin</p><h2>Welcome back</h2><p>Sign in to manage onboarding cases.</p></div>
          <label className="field-label">Email<span><Mail size={16} /><input value={email} onChange={(event) => setEmail(event.target.value)} type="email" autoComplete="email" required /></span></label>
          <label className="field-label">Password<span><LockKeyhole size={16} /><input value={password} onChange={(event) => setPassword(event.target.value)} type={showPassword ? "text" : "password"} autoComplete="current-password" required minLength={1} /><button type="button" className="mini-icon-button" onClick={() => setShowPassword((value) => !value)} aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? <EyeOff size={15} /> : <Eye size={15} />}</button></span></label>
          <label className="check-label"><input checked={remember} onChange={(event) => setRemember(event.target.checked)} type="checkbox" /> Remember this device</label>
          {mutation.error && <div className="form-error">{mutation.error.message}</div>}
          <button className="button primary-button login-submit" disabled={mutation.isPending || !email || !password}>{mutation.isPending ? "Signing in..." : "Sign in"}</button>
        </form>
      </section>
    </main>
  );
}
