import { getBrowserSession } from "./supabase";
import { env } from "./env";
export interface ErrorEnvelope {
  error: { code: string; message: string; details?: unknown };
}
export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
    public details?: unknown,
  ) {
    super(message);
    this.name = "ApiError";
  }
}
export async function apiRequest<T>(
  path: string,
  options: RequestInit & { accessToken?: string | null } = {},
): Promise<T> {
  if (!path.startsWith("/")) throw new Error("API path must start with /");
  const { accessToken, ...requestOptions } = options;
  const headers = new Headers(requestOptions.headers);
  headers.set("Accept", "application/json");
  // Mode discovery must never depend on a possibly stuck authentication SDK.
  const isPublic = path === "/api/config" || path === "/health";
  if (!isPublic && accessToken === undefined) {
    const { data, error } = await getBrowserSession();
    if (error) throw new ApiError(401, "SESSION_ERROR", "Your sign-in session could not be restored. Sign in again.");
    if (data.session)
      headers.set("Authorization", `Bearer ${data.session.access_token}`);
  } else if (!isPublic && accessToken) headers.set("Authorization", `Bearer ${accessToken}`);
  const controller = new AbortController();
  const cancel = () => controller.abort();
  requestOptions.signal?.addEventListener("abort", cancel, { once: true });
  if (requestOptions.signal?.aborted) cancel();
  let timedOut = false;
  // Analysis includes parsing and bounded AI calls; allow more time than discovery.
  const timer = setTimeout(() => {
    timedOut = true;
    controller.abort();
  }, path === "/api/resumes/analyze" ? 180000 : 15000);
  let response: Response;
  let body: unknown;
  try {
    response = await fetch(`${env.apiUrl}${path}`, {
      ...requestOptions,
      headers,
      signal: controller.signal,
    });
    body = await response.json().catch((error: unknown) => {
      if (controller.signal.aborted) throw error;
      return null;
    });
  } catch (error) {
    if (timedOut) throw new ApiError(0, "REQUEST_TIMEOUT", `ResuTruth did not respond in time at ${env.apiUrl}. Check that the backend is running, then retry.`);
    if (error instanceof Error && error.name === "AbortError") throw error;
    throw new ApiError(
      0,
      "NETWORK_ERROR",
      `Cannot reach the ResuTruth backend at ${env.apiUrl}. Keep its server running and check the API address in frontend/.env.local.`,
    );
  } finally {
    clearTimeout(timer);
    requestOptions.signal?.removeEventListener("abort", cancel);
  }
  if (!response.ok) {
    const envelope = body as Partial<ErrorEnvelope> | null;
    throw new ApiError(
      response.status,
      envelope?.error?.code || "REQUEST_FAILED",
      envelope?.error?.message ||
        (response.status === 404
          ? "This server does not expose the ResuTruth analysis endpoint. Check the backend port and restart the correct project."
          : "The request could not be completed. Please try again."),
      envelope?.error?.details,
    );
  }
  return body as T;
}
export const getHealth = () =>
  apiRequest<{ status: string; service: string }>("/health");
