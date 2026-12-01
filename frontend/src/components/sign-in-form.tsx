"use client";
import { useState } from "react";
import Link from "next/link";
import { getSupabase } from "@/lib/supabase";
import { useAuth } from "./auth-provider";
import { withTimeout } from "@/lib/timeout";
export function SignInForm() {
  const auth = useAuth();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  async function google() {
    setBusy(true);
    setError("");
    try {
      const client = getSupabase();
      if (!client)
        throw new Error(
          "Google sign-in needs your Supabase project. Add NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY in frontend/.env.local, enable Google in Supabase, and restart the frontend. Your Groq key only enables AI analysis.",
        );
      const { error } = await withTimeout(client.auth.signInWithOAuth({
        provider: "google",
        options: { redirectTo: `${window.location.origin}/auth/callback` },
      }), 10000, "Google sign-in did not open. Check your connection and Supabase Google settings, then try again.");
      if (error)
        throw new Error(
          "Google sign-in could not start. Check that Google is enabled in Supabase and try again.",
        );
      setBusy(false);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Sign-in failed.");
      setBusy(false);
    }
  }
  return (
    <div className="auth-form">
      <p>Use your Google account. No password to create or remember.</p>
      {auth.session ? (
        <Link className="button button-primary" href="/analyze">
          Continue to analysis →
        </Link>
      ) : (
        <button
          className="button button-primary"
          disabled={busy}
          onClick={google}
        >
          {busy ? "Opening Google…" : "Continue with Google"}
        </button>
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
