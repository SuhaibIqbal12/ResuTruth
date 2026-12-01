const apiUrl = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8001";
const parsed = new URL(apiUrl);
if (!["http:", "https:"].includes(parsed.protocol) || parsed.username || parsed.password || parsed.search || parsed.hash || parsed.pathname !== "/")
  throw new Error("NEXT_PUBLIC_API_URL must be an HTTP(S) origin without credentials, path or query");
export const env = { apiUrl: apiUrl.replace(/\/$/, "") };
