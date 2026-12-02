"use client";
import { useState } from "react";
import Link from "next/link";
import { getSupabase } from "@/lib/supabase";
import { useAuth } from "./auth-provider";
import { withTimeout } from "@/lib/timeout";
export function SignInForm() {
  const auth = useAuth();
  const [busy, setBusy] = useState<"google" | "github" | null>(null);
  const [error, setError] = useState("");
  async function signIn(provider: "google" | "github") {
    const label = provider === "google" ? "Google" : "GitHub";
    setBusy(provider);
    setError("");
    try {
      const client = getSupabase();
      if (!client)
        throw new Error(
          "Sign-in is unavailable because Supabase is not configured.",
        );
      const { error } = await withTimeout(client.auth.signInWithOAuth({
        provider,
        options: { redirectTo: `${window.location.origin}/auth/callback` },
      }), 10000, `${label} sign-in did not open. Please try again.`);
      if (error)
        throw new Error(
          `${label} sign-in could not start: ${error.message}`,
        );
      setBusy(null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
      setBusy(null);
    }
  }
  return (
    <div className="auth-form">
      <p>Use your Google or GitHub account. No password to create or remember.</p>
      {auth.session ? (
        <Link className="button button-primary" href="/analyze">
          Continue to analysis →
        </Link>
      ) : (
        <>
          <button className="button button-primary" disabled={busy !== null} onClick={() => signIn("google")}>
            {busy === "google" ? "Opening Google…" : "Continue with Google"}
          </button>
          <button className="button button-primary" disabled={busy !== null} onClick={() => signIn("github")}>
            {busy === "github" ? "Opening GitHub…" : "Continue with GitHub"}
          </button>
        </>
      )}
      {(error || auth.error) && (
        <p role="alert" className="upload-error">
          {error || auth.error}
        </p>
      )}
      {!auth.required && !auth.loading && (
        <div className="usage-banner">
          <p>Local development mode is enabled. You can analyze a PDF without signing in. Account quotas and saved history are disabled.</p>
          <Link className="button button-primary" href="/analyze">Continue to local analysis →</Link>
        </div>
      )}
      <p className="field-help">
        Only successful full AI analyses count toward your calendar-month limit.
        Pricing and usage are verified by the backend.
      </p>
    </div>
  );
}
