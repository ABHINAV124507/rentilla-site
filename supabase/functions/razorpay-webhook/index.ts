// Rentilla rent autopay: Razorpay calls this function after every autopay event (approved, debited, failed, stopped,
// cancelled, finished). It records the rent and the customer gets the matching email (see src/autopay.sql).
// Deploy: Supabase > Edge Functions > Deploy a new function > name it razorpay-webhook > paste this file.
// Then switch OFF "Verify JWT with legacy secret" / "Enforce JWT verification" for it: Razorpay can't log in to Supabase.
// Instead every request must carry Razorpay's signature (X-Razorpay-Signature: HMAC-SHA256 of the exact body, keyed with
// RAZORPAY_WEBHOOK_SECRET); anything unsigned or wrongly signed is refused before it touches the database.
// Secret (Supabase > Edge Functions > Secrets), added by the founder: RAZORPAY_WEBHOOK_SECRET, the same text as in
// Razorpay Dashboard > Accounts & Settings > Webhooks.

type Env = (name: string) => string | undefined;
const enc = new TextEncoder();

export async function handle(req: Request, env: Env): Promise<Response> {
  if (req.method !== "POST") return reply({ error: "Use POST" }, 405);
  const secret = env("RAZORPAY_WEBHOOK_SECRET") || "";
  if (secret.length < 12) return reply({ error: "Webhook secret not set" }, 500);
  const raw = await req.text();
  if (raw.length > 512000) return reply({ error: "Too large" }, 413);
  if (!(await signedByRazorpay(raw, req.headers.get("x-razorpay-signature") || "", secret))) return reply({ error: "Bad signature" }, 401);

  let ev: any;
  try { ev = JSON.parse(raw); } catch { return reply({ error: "Bad JSON" }, 400); }
  const name = String(ev.event || "");
  if (!name.startsWith("subscription.")) return reply({ ok: true, ignored: name });   // only autopay events matter here
  const sub = ev.payload?.subscription?.entity || {};
  const pay = ev.payload?.payment?.entity || null;
  const p = {
    event_id: req.headers.get("x-razorpay-event-id") || "body_" + (await sha256(raw)),
    event: name,
    created_at: ev.created_at,
    // only what's needed: no card, UPI ID, bank, email or phone details are passed on or stored
    sub: pick(sub, ["id", "status", "payment_method", "charge_at", "paid_count", "current_start", "current_end", "ended_at"]),
    pay: pay && pick(pay, ["id", "amount", "status", "method", "created_at", "error_code", "error_description"]),
  };
  const url = (env("SUPABASE_URL") || "").replace(/\/$/, ""), key = projectKey(env);
  if (!url || !key) return reply({ error: "The function can't see the Supabase project settings" }, 500);
  const headers: Record<string, string> = { apikey: key, "Content-Type": "application/json" };
  if (key.startsWith("eyJ")) headers.Authorization = "Bearer " + key;      // legacy service_role key
  try {
    const r = await fetch(`${url}/rest/v1/rpc/autopay_webhook`, { method: "POST", headers, body: JSON.stringify({ p }) });
    const j: any = await r.json().catch(() => null);
    // anything but 2xx makes Razorpay try again later (for up to 24 hours), so a database hiccup loses nothing
    if (!r.ok) return reply({ ok: false, error: (j && j.message) || `Database error ${r.status}` }, 500);
    return reply(j);
  } catch (e) {
    return reply({ ok: false, error: "Couldn't reach the database (" + (e as Error).message + ")" }, 503);
  }
}

async function signedByRazorpay(body: string, signature: string, secret: string): Promise<boolean> {
  if (!/^[0-9a-f]{64}$/i.test(signature)) return false;
  const key = await crypto.subtle.importKey("raw", enc.encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["verify"]);
  const sig = new Uint8Array(32);
  for (let i = 0; i < 32; i++) sig[i] = parseInt(signature.slice(i * 2, i * 2 + 2), 16);
  return crypto.subtle.verify("HMAC", key, sig, enc.encode(body));      // constant-time comparison
}

async function sha256(s: string): Promise<string> {
  const h = new Uint8Array(await crypto.subtle.digest("SHA-256", enc.encode(s)));
  return Array.from(h, (b) => b.toString(16).padStart(2, "0")).join("");
}

function projectKey(env: Env): string {
  try { const all = JSON.parse(env("SUPABASE_SECRET_KEYS") || "{}"); if (all.default) return all.default; } catch { /* legacy keys */ }
  return env("SUPABASE_SERVICE_ROLE_KEY") || "";
}

const pick = (o: any, keys: string[]) => Object.fromEntries(keys.filter((k) => o && o[k] !== undefined).map((k) => [k, o[k]]));
const reply = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: { "Content-Type": "application/json" } });

// @ts-ignore: Deno is the Supabase Edge runtime (absent when the tests import this file)
if (typeof Deno !== "undefined") Deno.serve((req: Request) => handle(req, (k: string) => Deno.env.get(k)));
