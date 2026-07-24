import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, FileUp, Loader2, Trash2 } from "lucide-react";
import { FormEvent, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { createCase, uploadCv } from "../lib/api";

const departments = ["Engineering", "Human Resources", "Finance", "Marketing", "Operations", "Sales"];
const languages = ["French", "English", "Arabic"];

export function CaseNewPage() {
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const [file, setFile] = useState<File | null>(null);
  const [draft, setDraft] = useState(false);
  const [form, setForm] = useState({
    first_name: "",
    last_name: "",
    email: "",
    job_title: "",
    department: "Engineering",
    start_date: "",
    preferred_language: "French",
    location: "Rabat",
  });
  const mutation = useMutation({
    mutationFn: async () => {
      const created = await createCase(form);
      if (!draft) {
        if (!file) throw new Error("A CV is required to create an onboarding case.");
        await uploadCv(created.id, file);
      }
      return created;
    },
    onSuccess: async (created) => {
      await queryClient.invalidateQueries({ queryKey: ["cases"] });
      navigate(`/cases/${created.id}`);
    },
  });

  function submit(event: FormEvent, asDraft = false) {
    event.preventDefault();
    setDraft(asDraft);
    mutation.mutate();
  }

  function pick(next: File | null) {
    if (!next) return;
    const okType = [".pdf", ".docx"].some((extension) => next.name.toLowerCase().endsWith(extension));
    if (!okType || next.size > 8 * 1024 * 1024) return;
    setFile(next);
  }

  return (
    <div className="page">
      <div className="detail-nav"><Link to="/cases"><ArrowLeft size={17} />Back to cases</Link></div>
      <form className="case-form" onSubmit={(event) => submit(event, false)}>
        <section className="form-panel">
          <div className="section-heading"><div><h3>Employee information</h3><p>These fields shape the profile analysis and 30-day plan context.</p></div></div>
          <div className="form-grid">
            <Field label="First name" value={form.first_name} onChange={(value) => setForm({ ...form, first_name: value })} required />
            <Field label="Last name" value={form.last_name} onChange={(value) => setForm({ ...form, last_name: value })} required />
            <Field label="Email" value={form.email} type="email" onChange={(value) => setForm({ ...form, email: value })} required />
            <Field label="Job title" value={form.job_title} onChange={(value) => setForm({ ...form, job_title: value })} required />
            <label className="field-label">Department<span><select value={form.department} onChange={(event) => setForm({ ...form, department: event.target.value })}>{departments.map((item) => <option key={item}>{item}</option>)}</select></span></label>
            <Field label="Start date" value={form.start_date} type="date" onChange={(value) => setForm({ ...form, start_date: value })} required />
            <label className="field-label">Preferred language<span><select value={form.preferred_language} onChange={(event) => setForm({ ...form, preferred_language: event.target.value })}>{languages.map((item) => <option key={item}>{item}</option>)}</select></span></label>
            <Field label="Location" value={form.location} onChange={(value) => setForm({ ...form, location: value })} />
          </div>
        </section>

        <section className="form-panel">
          <div className="section-heading"><div><h3>Documents</h3><p>The CV is mandatory for plan generation. Contract and ID documents are intentionally not required for this MVP.</p></div></div>
          <label className="drop-zone" onDragOver={(event) => event.preventDefault()} onDrop={(event) => { event.preventDefault(); pick(event.dataTransfer.files[0]); }}>
            <FileUp size={24} />
            <strong>{file ? file.name : "Drop CV here or choose a file"}</strong>
            <span>PDF or DOCX, maximum 8 MB</span>
            <input type="file" accept=".pdf,.docx" onChange={(event) => pick(event.target.files?.[0] ?? null)} />
          </label>
          {file && <div className="file-pill"><span>{(file.size / 1024).toFixed(1)} KB</span><button type="button" className="mini-icon-button" onClick={() => setFile(null)} aria-label="Remove file"><Trash2 size={15} /></button></div>}
          {mutation.error && <div className="form-error">{mutation.error.message}</div>}
        </section>

        <div className="form-actions"><Link className="button secondary-button" to="/cases">Cancel</Link><button className="button secondary-button" type="button" onClick={(event) => submit(event as unknown as FormEvent, true)} disabled={mutation.isPending}>Save draft</button><button className="button primary-button" disabled={mutation.isPending}>{mutation.isPending && <Loader2 size={15} className="spinning" />}{mutation.isPending ? "Creating..." : "Create onboarding case"}</button></div>
      </form>
    </div>
  );
}

function Field({ label, value, onChange, type = "text", required = false }: { label: string; value: string; onChange: (value: string) => void; type?: string; required?: boolean }) {
  return <label className="field-label">{label}<span><input value={value} onChange={(event) => onChange(event.target.value)} type={type} required={required} /></span></label>;
}
