"use client";
import {
  createContext,
  useContext,
  useEffect,
  useState,
  useCallback,
  useRef,
} from "react";
import type { Session } from "@supabase/supabase-js";
import { getSupabase, getBrowserSession } from "@/lib/supabase";
import { apiRequest } from "@/lib/api";
import { withTimeout } from "@/lib/timeout";
export interface Account {
  plan: "free" | "plus";
  used: number;
  limit: number;
  in_progress: number;
  period_end: string;
  timezone: string;
}
const Context = createContext<{
  loading: boolean;
  required: boolean;
  session: Session | null;
  account: Account | null;
  error: string;
  refresh: () => Promise<void>;
  signOut: () => Promise<void>;
}>({
  loading: true,
  required: true,
  session: null,
  account: null,
  error: "",
  refresh: async () => {},
  signOut: async () => {},
});
export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [loading, setLoading] = useState(true);
  const [required, setRequired] = useState(true);
  const [session, setSession] = useState<Session | null>(null);
  const [account, setAccount] = useState<Account | null>(null);
  const [error, setError] = useState("");
  const revision = useRef(0);
  const invalidate = useCallback(() => { revision.current++; }, []);
  const refresh = useCallback(async () => {
    const current = ++revision.current;
    try {
      const config = await apiRequest<{ auth_required: boolean }>(
        "/api/config",
      );
      if (current !== revision.current) return;
      if (typeof config?.auth_required !== "boolean")
        throw new Error("The selected backend returned an invalid configuration. Check NEXT_PUBLIC_API_URL and restart the correct backend.");
      setRequired(config.auth_required);
      if (!config.auth_required) {
        setSession(null);
        setAccount(null);
        setError("");
        return;
      }
      const supabase = getSupabase();
      if (!supabase)
        throw new Error(
          "Google sign-in is not configured in frontend/.env.local. Add NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY, enable Google in Supabase, then restart the frontend. For local testing only, the backend can use AUTH_REQUIRED=false.",
        );
      const { data, error: sessionError } = await getBrowserSession();
      if (current !== revision.current) return;
      if (sessionError)
        throw new Error(
          "Your sign-in session could not be restored. Sign in again.",
        );
      const nextAccount = data.session
        ? await apiRequest<Account>("/api/account", { accessToken: data.session.access_token })
        : null;
      if (current !== revision.current) return;
      setSession(data.session);
      setAccount(nextAccount);
      setError("");
    } catch (err) {
      if (current !== revision.current) return;
      setError(
        err instanceof Error ? err.message : "Account status is unavailable.",
      );
      setAccount(null);
    } finally {
      if (current === revision.current) setLoading(false);
    }
  }, []);
  useEffect(() => {
    const initial = window.setTimeout(() => void refresh(), 0);
    const supabase = getSupabase();
    // Do not await SDK methods from inside its auth-event lock.
    const subscription = supabase?.auth.onAuthStateChange(() => {
      setTimeout(() => void refresh(), 0);
    }).data.subscription;
    const onFocus = () => void refresh();
    window.addEventListener("focus", onFocus);
    return () => {
      invalidate();
      window.clearTimeout(initial);
      subscription?.unsubscribe();
      window.removeEventListener("focus", onFocus);
    };
  }, [refresh, invalidate]);
  return (
    <Context.Provider
      value={{
        loading,
        required,
        session,
        account,
        error,
        refresh,
        signOut: async () => {
          try {
            const client = getSupabase();
            if (client) {
              const { error } = await withTimeout(client.auth.signOut(), 10000, "Sign out timed out. Check your connection and retry.");
              if (error) throw new Error("Sign out failed. Try again.");
            }
            revision.current++;
            setSession(null);
            setAccount(null);
            await refresh();
          } catch (err) {
            setError(err instanceof Error ? err.message : "Sign out failed. Try again.");
          }
        },
      }}
    >
      {children}
    </Context.Provider>
  );
}
export const useAuth = () => useContext(Context);
