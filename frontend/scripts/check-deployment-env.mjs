// Runs before cloud bundling; never prints key values.
/** @param {Record<string, string | undefined>} env */
export function validateDeploymentEnv(env = process.env) {
  const hosted = env.VERCEL === "1" || env.RESUTRUTH_DEPLOYMENT === "true";
  for (const [key, value] of Object.entries(env)) {
    if (key.startsWith("NEXT_PUBLIC_") && value && /SECRET|SERVICE_ROLE|GROQ_API_KEY|GEMINI_API_KEY|RAZORPAY_KEY_SECRET|WEBHOOK_SECRET/.test(key))
      throw new Error(`Remove backend-only ${key} from public build variables.`);
  }
  const publicKey = (env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY || "").trim();
  if (publicKey.startsWith("sb_secret_")) throw new Error("A privileged Supabase key must never be bundled for browsers.");
  if (publicKey.startsWith("eyJ")) {
    let role;
    try { role = JSON.parse(Buffer.from(publicKey.split(".")[1], "base64url").toString()).role; } catch { throw new Error("Invalid public Supabase key format."); }
    if (role !== "anon") throw new Error("Only an anon/publishable Supabase key may be public.");
  }
  function origin(name, required) {
    const value = env[name];
    if (!value) { if (required) throw new Error(`${name} is required for cloud builds.`); return; }
    let url;
    try { url = new URL(value); } catch { throw new Error(`${name} must be a valid HTTP(S) origin.`); }
    if (!["http:","https:"].includes(url.protocol) || url.username || url.password || url.search || url.hash || url.pathname !== "/") throw new Error(`${name} must be an HTTP(S) origin without credentials, path or query.`);
    if (hosted && (url.protocol !== "https:" || ["localhost","127.0.0.1","[::1]"].includes(url.hostname))) throw new Error(`${name} must be a remote HTTPS origin in cloud builds.`);
  }
  origin("NEXT_PUBLIC_API_URL", hosted);
  origin("NEXT_PUBLIC_SUPABASE_URL", hosted);
  if (hosted && !publicKey) throw new Error("NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY is required for cloud builds.");
  if (hosted && !publicKey.startsWith("sb_publishable_") && !publicKey.startsWith("eyJ")) throw new Error("Use a Supabase publishable/anon key for public builds.");
  const source = env.NEXT_PUBLIC_SOURCE_URL;
  if (source) { let url; try { url=new URL(source); } catch { throw new Error("NEXT_PUBLIC_SOURCE_URL must be a public HTTPS source-code URL."); } if(url.protocol!=="https:" || url.username || url.password || url.hash || url.search) throw new Error("NEXT_PUBLIC_SOURCE_URL must be a public HTTPS source-code URL."); }
  if (hosted && !source) throw new Error("NEXT_PUBLIC_SOURCE_URL is required to offer this public release's corresponding source.");
}
