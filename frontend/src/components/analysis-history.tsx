"use client";
import Link from "next/link";
import { useEffect, useState, useCallback } from "react";
import { ArrowRight, FileText, ShieldCheck, Trash2 } from "lucide-react";
import { useAuth } from "./auth-provider";
import { apiRequest } from "@/lib/api";
import { historyLabels, type HistoryRecord, type HistoryList } from "@/lib/history";

const badge = { VERIFIED: "Verified", INTERPRETATION: "AI Interpretation", NEEDS_USER_VERIFICATION: "Needs Verification" };
const date = (value: string) => new Intl.DateTimeFormat("en-IN", { day: "numeric", month: "short", year: "numeric", timeZone: "UTC" }).format(new Date(value));

export function AnalysisHistory({ analysisId }: { analysisId?: string }) {
  const auth = useAuth();
  if (auth.loading) return <div className="history-skeleton" role="status">Checking sign-in…</div>;
  if (!auth.session || !auth.required) return <div className="history-empty"><ShieldCheck /><h2>History belongs to your account.</h2><p>Sign in with Google to view your saved analysis summaries. Local unmetered mode does not save history.</p><Link href="/sign-in" className="button button-primary">Sign in</Link></div>;
  return <HistoryContent key={`${auth.session.user.id}:${analysisId || "recent"}`} analysisId={analysisId} />;
}

function HistoryContent({ analysisId }: { analysisId?: string }) {
  const [records, setRecords] = useState<HistoryRecord[]>([]);
  const [cursor, setCursor] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [confirm, setConfirm] = useState<string | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleted, setDeleted] = useState(false);
  const [notice, setNotice] = useState("");
  const load = useCallback(async (signal?: AbortSignal, before?: string) => {
    setLoading(true);
    setError("");
    try {
      if (analysisId) {
        const record = await apiRequest<HistoryRecord>(`/api/history/${encodeURIComponent(analysisId)}`, { signal, cache: "no-store" });
        setRecords([record]);
      } else {
        const result = await apiRequest<HistoryList>(`/api/history${before ? `?before=${encodeURIComponent(before)}` : ""}`, { signal, cache: "no-store" });
        setRecords(previous => before ? [...previous, ...result.analyses] : result.analyses);
        setCursor(result.next_cursor);
      }
    } catch (err) {
      if (!signal?.aborted) setError(err instanceof Error ? err.message : "History could not be loaded.");
    } finally { if (!signal?.aborted) setLoading(false); }
  }, [analysisId]);
  useEffect(() => { const controller = new AbortController(); const timer = setTimeout(() => void load(controller.signal), 0); return () => { clearTimeout(timer); controller.abort(); }; }, [load]);
  async function remove(id: string) {
    setDeleting(true); setError("");
    try {
      await apiRequest(`/api/history/${encodeURIComponent(id)}`, { method: "DELETE" });
      setConfirm(null); setNotice("Saved summary and its temporary retry result deleted. Monthly usage is unchanged.");
      if (analysisId) { setRecords([]); setDeleted(true); } else await load();
    } catch (err) { setError(err instanceof Error ? err.message : "Deletion failed. Try again."); }
    finally { setDeleting(false); }
  }
  return <section aria-label={analysisId ? "Saved analysis summary" : "Recent Analyses"}>
    <div className="history-privacy"><ShieldCheck size={19} /><p>Saved history contains scores and category summaries. Original PDFs, resume text, quotes and job descriptions are not saved in history. <Link href="/privacy">Privacy & retention</Link></p></div>
    {notice && <p className="history-notice" role="status">{notice}</p>}
    {error && <div className="upload-error" role="alert"><p>{error}</p><button type="button" onClick={() => void load()}>Retry history</button></div>}
    {loading && <div className="history-skeleton" role="status">Loading analysis history…</div>}
    {!loading && !error && records.length === 0 && <div className="history-empty"><FileText size={32} /><h2>{deleted ? "Summary deleted." : "Your next chapter starts here."}</h2><p>{deleted ? "Deletion does not refund a used analysis or delete your Supabase or AI-provider records." : "No saved analyses yet. Completed analyses will appear here after you sign in and analyze a resume."}</p><Link href="/analyze" className="button button-primary">Analyze a resume <ArrowRight size={16} /></Link>{analysisId && <Link href="/dashboard">Back to Recent Analyses</Link>}</div>}
    <div className={analysisId ? "history-detail" : "history-list"}>
      {records.map(record => {
        const score = record.summary.scores.find(s => s.key === "overall")?.value;
        return <article className="history-record" key={record.analysis_id}>
          <div className="history-record-heading"><div><p className="eyebrow">{date(record.created_at)} · UTC</p><h2>{analysisId ? record.summary.target_role : <Link href={`/dashboard/${record.analysis_id}`}>{record.summary.target_role} <ArrowRight size={19} /></Link>}</h2><p>{record.summary.experience_level} · {record.counted ? "Full analysis · 1 credit counted" : "Deterministic results · no credit counted"}</p></div><div className="history-truth-score"><span>{score ?? "—"}</span><small>Truth Score{record.summary.provisional ? " · provisional" : ""}</small></div></div>
          {analysisId && <>
            <div className="history-score-grid">{record.summary.scores.map(s => <div key={s.key}><span>{historyLabels[s.key] || s.key}</span><strong>{s.value ?? "—"}</strong></div>)}</div>
            <p className="field-help">{record.summary.assessed_weight}% of scoring weight was assessable. Scores are the original analysis values; unavailable dimensions remain unscored. These are editorial estimates, not hiring predictions.</p>
            <h3>Finding summaries</h3><p className="field-help">Grouped by category to avoid keeping identifying resume passages. Original wording and PDF annotations are available only in the current analysis tab. Re-upload for a new full analysis.</p>
            {record.summary.finding_summaries.length === 0 ? <p>No finding summaries were saved.</p> : <div className="history-findings">{record.summary.finding_summaries.map((f, index) => <div key={index} className={`history-finding ${f.severity}`}><div><strong>{historyLabels[f.category] || "Resume feedback"}</strong><span>{f.count} {f.severity === "strength" ? "strength" : f.severity === "warning" ? "priority concern" : f.severity === "improvement" ? "improvement" : "observation"}{f.count === 1 ? "" : "s"}</span></div><div><span className="evidence-badge">{badge[f.verification_status]}</span><small>{Math.round(f.confidence * 100)}% average confidence</small>{f.requires_user_verification && <small>Requires your verification</small>}</div></div>)}</div>}
            <p className="field-help">Saved on the {record.plan.toUpperCase()} plan · {record.summary.jd_provided ? "JD supplied; its text is not retained in history" : "No JD supplied"}.</p>
          </>}
          <div className="history-actions">{!analysisId && <Link href={`/dashboard/${record.analysis_id}`}>Open summary <ArrowRight size={15} /></Link>}{confirm === record.analysis_id ? <div className="history-confirm"><p>Delete this summary and its temporary retry copy? Usage and billing records remain; credits are not refunded.</p><button type="button" disabled={deleting} onClick={() => void remove(record.analysis_id)}>{deleting ? "Deleting…" : "Confirm deletion"}</button><button type="button" disabled={deleting} onClick={() => setConfirm(null)}>Keep summary</button></div> : <button type="button" onClick={() => setConfirm(record.analysis_id)} aria-label={`Delete ${record.summary.target_role} analysis`}><Trash2 size={15} /> Delete</button>}</div>
        </article>;
      })}
    </div>
    {!analysisId && cursor && !loading && <button className="button button-secondary" type="button" onClick={() => void load(undefined, cursor)}>Older analyses</button>}
  </section>;
}
