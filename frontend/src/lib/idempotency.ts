// Persist only an opaque request ID and input fingerprint in this tab, never PDF/text.
import type { AnalysisOptions } from "./analysis";
interface Pending {
  digest: string;
  id: string;
}
export async function pendingAnalysis(
  file: File,
  options: AnalysisOptions,
  userId: string,
  storage?: Storage,
) {
  if (!crypto.subtle || !crypto.randomUUID)
    throw new Error(
      "Open ResuTruth using localhost or HTTPS to start an analysis securely.",
    );
  const bytes = new Uint8Array(await file.arrayBuffer());
  const context = new TextEncoder().encode(
    JSON.stringify(Object.fromEntries(Object.entries(options).sort())),
  );
  const input = new Uint8Array(bytes.length + context.length + 1);
  input.set(bytes);
  input.set(context, bytes.length + 1);
  const digest = Array.from(
    new Uint8Array(await crypto.subtle.digest("SHA-256", input)),
  )
    .map((b) => b.toString(16).padStart(2, "0"))
    .join("");
  const key = `resutruth-pending:${userId}`;
  let previous: Pending | null = null;
  try {
    previous = JSON.parse((storage ?? sessionStorage).getItem(key) || "null");
  } catch {
    /* Malformed/stale browser state is ignored. */
  }
  const id =
    previous?.digest === digest && /^[0-9a-f-]{36}$/i.test(previous.id)
      ? previous.id
      : crypto.randomUUID();
  try {
    (storage ?? sessionStorage).setItem(key, JSON.stringify({ digest, id }));
  } catch {
    /* The component ref still protects retries in restricted browsers. */
  }
  return id;
}
export function clearPending(userId: string, storage?: Storage) {
  try {
    (storage ?? sessionStorage).removeItem(`resutruth-pending:${userId}`);
  } catch {
    /* Storage may be disabled. */
  }
}
