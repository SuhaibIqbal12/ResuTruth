"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { getSupabase, getBrowserSession } from "@/lib/supabase";
export default function CallbackPage() {
  const router = useRouter();
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    async function finish() {
      try {
        if (new URLSearchParams(window.location.search).has("error") || new URLSearchParams(window.location.hash.slice(1)).has("error"))
          throw new Error(
            "Google sign-in was cancelled or could not finish. Please try again.",
          );
        const client = getSupabase();
        if (!client) throw new Error("Supabase sign-in is not configured.");
        // getSession waits for the SDK's automatic PKCE exchange (detectSessionInUrl).
        const { data, error } = await getBrowserSession();
        if (error || !data.session)
          throw new Error(
            "This sign-in link expired or was opened in another browser. Start sign-in again here.",
          );
        if (active) router.replace("/analyze");
      } catch (err) {
        if (active)
          setError(
            err instanceof Error ? err.message : "Sign-in could not finish.",
          );
      }
    }
    void finish();
    return () => {
      active = false;
    };
  }, [router]);
  return (
    <main id="main" className="container coming-soon">
      <h1>{error ? "Let’s try signing in again." : "Finishing sign-in…"}</h1>
      {error && (
        <>
          <p role="alert">{error}</p>
          <Link href="/sign-in">Back to sign in</Link>
        </>
      )}
    </main>
  );
}
