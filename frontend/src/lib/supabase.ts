import { createClient, type SupabaseClient } from "@supabase/supabase-js";
import { withTimeout } from "./timeout";
let client: SupabaseClient | null = null;
export function getSupabase() {
  if (typeof window === "undefined") return null;
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY;
  if (!url || !key || key.startsWith("sb_secret_")) return null;
  try {
    const parsed = new URL(url);
    if (
      !["http:", "https:"].includes(parsed.protocol) ||
      parsed.username ||
      parsed.password
    )
      return null;
    if (
      key.startsWith("eyJ") &&
      JSON.parse(atob(key.split(".")[1].replace(/-/g, "+").replace(/_/g, "/")))
        .role !== "anon"
    )
      return null;
  } catch {
    return null;
  }
  client ??= createClient(url, key, {
    auth: {
      flowType: "pkce",
      detectSessionInUrl: true,
      persistSession: true,
      autoRefreshToken: true,
    },
  });
  return client;
}

export async function getBrowserSession() {
  const supabase = getSupabase();
  if (!supabase) return { data: { session: null }, error: null };
  return withTimeout(
    supabase.auth.getSession(),
    10000,
    "Sign-in is taking too long. Check your connection and Supabase configuration, then retry.",
  );
}
