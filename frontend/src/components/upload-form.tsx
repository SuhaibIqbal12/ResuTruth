"use client";
import Link from "next/link";
import { UsageMeter } from "./usage-meter";
import { useAuth } from "./auth-provider";
import { ApiError } from "@/lib/api";
import { pendingAnalysis, clearPending } from "@/lib/idempotency";
import { plusCta } from "@/lib/plans";
import {
  useEffect,
  useRef,
  useState,
  type FormEvent,
  type DragEvent,
} from "react";
import { Upload, FileText, X, ArrowRight, ShieldCheck } from "lucide-react";
import {
  EXPERIENCE_LEVELS,
  TARGET_ROLES,
  ROAST_MODES,
  validateFile,
  analyzeResume,
  type AnalysisOptions,
  type AnalysisResponse,
} from "@/lib/analysis";
import { LoadingState } from "./ui";
import { ResultsDashboard, DashboardSkeleton } from "./results-dashboard";
export function UploadForm() {
  const auth = useAuth();
  return <AccountUploadForm key={auth.session?.user.id || "anonymous"} />;
}
function AccountUploadForm() {
  const auth = useAuth();
  const analysisId = useRef<string | null>(null);
  const quotaReached =
    !!auth.account && auth.account.used >= auth.account.limit;
  const accountBlocked =
    auth.loading ||
    !!auth.error ||
    (auth.required && (!auth.session || !auth.account)) ||
    quotaReached;
  const input = useRef<HTMLInputElement>(null);
  const controller = useRef<AbortController | null>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragging, setDragging] = useState(false);
  const [error, setError] = useState("");
  const [startNew, setStartNew] = useState(false);
  const [busy, setBusy] = useState(false);
  const [result, setResult] = useState<AnalysisResponse | null>(null);
  const [options, setOptions] = useState<AnalysisOptions>({
    target_role: "Software Engineer",
    experience_level: "Student / Fresher",
    job_description: "",
    roast_mode: "Constructive",
  });
  useEffect(() => () => controller.current?.abort(), []);
  function selectFile(files: FileList | null) {
    if (busy) return;
    analysisId.current = null;
    setResult(null);
    setError("");
    if (!files || files.length === 0) return;
    if (files.length !== 1) {
      setFile(null);
      setError("Select one PDF at a time.");
      return;
    }
    const selected = files[0];
    const message = validateFile(selected);
    setFile(message ? null : selected);
    setError(message || "");
    if (message && input.current) input.current.value = "";
  }
  function drop(event: DragEvent<HTMLButtonElement>) {
    event.preventDefault();
    setDragging(false);
    selectFile(event.dataTransfer.files);
  }
  function update<K extends keyof AnalysisOptions>(
    key: K,
    value: AnalysisOptions[K],
  ) {
    analysisId.current = null;
    setOptions((previous) => ({ ...previous, [key]: value }));
    setResult(null);
    setError("");
  }
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy || accountBlocked) return;
    if (!file) {
      setError("Select a PDF before continuing.");
      return;
    }
    const message = validateFile(file);
    if (message) {
      setError(message);
      return;
    }
    setBusy(true);
    setError("");
    setResult(null);
    const requestController = new AbortController();
    controller.current = requestController;
    try {
      analysisId.current ??= await pendingAnalysis(
        file,
        options,
        auth.session?.user.id || "local",
      );
      setResult(
        await analyzeResume(
          file,
          options,
          requestController.signal,
          analysisId.current,
          auth.session?.access_token ?? null,
        ),
      );
      clearPending(auth.session?.user.id || "local");
      void auth.refresh();
    } catch (err) {
      setStartNew(
        err instanceof ApiError &&
          ["ANALYSIS_ALREADY_COMPLETED", "ANALYSIS_CONFLICT"].includes(
            err.code,
          ),
      );
      void auth.refresh();
      setError(
        err instanceof Error && err.name === "AbortError"
          ? "Processing cancelled. You can try again."
          : err instanceof Error
            ? err.message
            : "The PDF could not be processed. Please try again.",
      );
    } finally {
      setBusy(false);
      controller.current = null;
    }
  }
  if (result && file)
    return (
      <ResultsDashboard
        result={result}
        file={file}
        onReset={() => {
          analysisId.current = null;
          setResult(null);
        }}
      />
    );
  return (
    <>
      <div className="usage-banner" aria-live="polite">
        {auth.loading ? (
          <p>Checking account and usage…</p>
        ) : auth.error ? (
          <>
            <p role="alert">{auth.error}</p>
            <button type="button" onClick={() => void auth.refresh()}>
              Retry account check
            </button>
          </>
        ) : !auth.required ? (
          <p>
            Local development mode · authentication and monthly limits are
            disabled.
          </p>
        ) : !auth.session ? (
          <p>
            <Link href="/sign-in">Sign in with Google</Link> to use your monthly
            analyses. Sign in before submitting your PDF.
          </p>
        ) : auth.account ? (
          <>
            <p>
              {auth.account.plan.toUpperCase()} · {auth.account.used} /{" "}
              {auth.account.limit} analyses used
              {auth.account.in_progress
                ? ` · ${auth.account.in_progress} processing`
                : ""}
            </p>
            {quotaReached && (
              <>
                <p>
                  {auth.account.plan === "free"
                    ? `You've used your ${auth.account.limit} free analyses this month.`
                    : `You've used your ${auth.account.limit} Plus analyses this month.`}
                </p>
                {auth.account.plan === "free" && (
                  <Link href="/checkout">{plusCta} · test checkout / setup</Link>
                )}
              </>
            )}
            <UsageMeter used={auth.account.used} limit={auth.account.limit} />
            <small>
              Next calendar period: {auth.account.period_end} (UTC). Only
              successful full AI analyses count.
            </small>
          </>
        ) : null}
      </div>
      <form onSubmit={submit} className="upload-form" aria-busy={busy}>
        <fieldset disabled={busy} className="upload-fields">
          <legend className="sr-only">Resume and analysis settings</legend>
          <div className="upload-columns">
            <section className="file-section">
              <p className="form-step">01 / YOUR RESUME</p>
              <h2>Bring the evidence.</h2>
              <p className="field-help">Text-based PDF only. Maximum 10 MB.</p>
              <button
                type="button"
                className={`drop-zone ${dragging ? "dragging" : ""}`}
                onClick={() => input.current?.click()}
                onDragOver={(event) => {
                  event.preventDefault();
                  if (!busy) setDragging(true);
                }}
                onDragLeave={() => setDragging(false)}
                onDrop={drop}
                aria-describedby="upload-file-help"
                aria-label="Choose Resume PDF"
              >
                <Upload size={32} />
                <strong>
                  {dragging ? "Drop your PDF here" : "Drop your resume here"}
                </strong>
                <span>
                  PDF up to 10 MB
                </span>
                <span className="drop-choose">
                  Choose Resume <ArrowRight size={13} />
                </span>
              </button>
              <label className="file-picker-label sr-only" htmlFor="resume-file">
                Choose PDF from your device
              </label>
              <input
                ref={input}
                id="resume-file"
                className="file-picker sr-only"
                type="file"
                accept=".pdf,application/pdf"
                aria-describedby="upload-file-help"
                onChange={(event) => selectFile(event.target.files)}
              />
              <p id="upload-file-help" className="field-help">
                We extract selectable text. Scanned or image-only PDFs need OCR,
                which is not available yet.
              </p>

              {file && (
                <div className="selected-file">
                  <FileText size={23} />
                  <div>
                    <strong>{file.name}</strong>
                    <span>
                      {file.size.toLocaleString()} bytes ·{" "}
                      {(file.size / 1024 / 1024).toFixed(2)} MB
                    </span>
                  </div>
                  <button type="button" onClick={() => input.current?.click()}>
                    Change
                  </button>
                  <button
                    type="button"
                    aria-label="Remove selected file"
                    onClick={() => {
                      if (input.current) input.current.value = "";
                      analysisId.current = null;
                      setFile(null);
                      setResult(null);
                      setError("");
                    }}
                  >
                    <X size={17} />
                  </button>
                </div>
              )}
              <p className="upload-privacy">
                <ShieldCheck size={17} />
                <span>
                  Your resume is processed to generate analysis. Personal information may be sent to configured AI providers as required for analysis.
                  {" "}<Link href="/privacy">Privacy & retention</Link> · Best-effort identifier redaction; no permanent raw PDF storage.
                </span>
              </p>
            </section>
            <section className="settings-section">
              <p className="form-step">02 / YOUR CONTEXT</p>
              <h2>Make it relevant.</h2>
              <label htmlFor="target-role">Target Role</label>
              <select
                id="target-role"
                value={options.target_role}
                onChange={(event) =>
                  update(
                    "target_role",
                    event.target.value as AnalysisOptions["target_role"],
                  )
                }
              >
                {TARGET_ROLES.map((role) => (
                  <option key={role}>{role}</option>
                ))}
              </select>
              <label htmlFor="experience-level">Experience Level</label>
              <select
                id="experience-level"
                value={options.experience_level}
                onChange={(event) =>
                  update(
                    "experience_level",
                    event.target.value as AnalysisOptions["experience_level"],
                  )
                }
              >
                {EXPERIENCE_LEVELS.map((level) => (
                  <option key={level}>{level}</option>
                ))}
              </select>
              <label htmlFor="job-description">
                Job Description <span>optional</span>
              </label>
              <textarea
                id="job-description"
                rows={5}
                maxLength={20000}
                value={options.job_description}
                onChange={(event) =>
                  update("job_description", event.target.value)
                }
                placeholder="Paste the job description for role-alignment feedback…"
                aria-describedby="jd-help"
              />
              <p className="field-help" id="jd-help">
                {options.job_description.length.toLocaleString()} / 20,000
                characters · Compare the JD against real resume evidence.
              </p>
              <fieldset className="roast-choice">
                <legend>Roast Mode</legend>
                <div>
                  {ROAST_MODES.map((mode) => (
                    <label
                      key={mode}
                      className={options.roast_mode === mode ? "chosen" : ""}
                    >
                      <input
                        type="radio"
                        name="roast-mode"
                        value={mode}
                        checked={options.roast_mode === mode}
                        onChange={() => update("roast_mode", mode)}
                      />
                      <span>{mode}<small>{mode === "Constructive" ? "Helpful and professional" : mode === "Brutal" ? "Direct and unapologetic" : "Maximum roast. Same facts."}</small></span>
                    </label>
                  ))}
                </div>
                <p className="field-help">
                  Changes the delivery, never the facts, evidence or score.
                </p>
              </fieldset>
            </section>
          </div>
        </fieldset>
        {error && (
          <div className="upload-error" role="alert">
            {error}
            {startNew && (
              <button
                type="button"
                onClick={() => {
                  clearPending(auth.session?.user.id || "local");
                  analysisId.current = null;
                  setError("");
                  setStartNew(false);
                }}
              >
                Start a new analysis (uses a credit if successful)
              </button>
            )}
          </div>
        )}
        <div className="submit-row">
          <div>
            <p>Start with facts.</p>
            <span>
              PDF extraction, deterministic checks, and optional AI feedback
              through Truth Check.
            </span>
          </div>
          <button
            type="submit"
            disabled={busy || accountBlocked}
            aria-describedby={accountBlocked ? "analysis-blocked-reason" : undefined}
            className="button button-primary"
          >
            {busy ? "Processing your PDF…" : "🔥 Analyze & Roast My Resume"}
          </button>
        </div>
        {accountBlocked && (
          <p id="analysis-blocked-reason" className="field-help">
            {auth.loading ? "Checking the backend and your account…" : auth.error
              ? "Analysis is paused because the account check failed. Use Retry account check above."
              : auth.required && !auth.session
                ? <> <Link href="/sign-in">Sign in with Google</Link> to enable analysis.</>
                : quotaReached ? "Your monthly analysis limit has been reached. See your usage above."
                : "Your account usage must be verified before analysis can start."}
          </p>
        )}
        {busy && (
          <div className="processing-row">
            <LoadingState message="Extracting evidence, analyzing, and running Truth Check…" />
            <button type="button" onClick={() => controller.current?.abort()}>
              Cancel
            </button>
          </div>
        )}
      </form>
      {busy && <DashboardSkeleton />}
    </>
  );
}
