// Rentilla rent autopay: the team's buttons in the orders dashboard (rentilla.in/admin/) call this function,
// and so does the customer's own "Set up autopay" button on rentilla.in/profile/ (create only, for their own order).
//   status  — is Razorpay connected? (test or live keys; never returns the keys)
//   create  — make a Razorpay subscription for an order's monthly rent and email the customer the approval link
//   refresh — read the autopay's state from Razorpay and record any debit the webhook missed
//   cancel  — stop all future debits
// Deploy: Supabase > Edge Functions > Deploy a new function > name it razorpay-autopay > paste this file.
// Then switch OFF "Verify JWT with legacy secret" / "Enforce JWT verification" for it: the function checks the login
// itself (a team member in public.admins, or a customer logged in with their mobile number), which also works
// with Supabase's new API keys.
// Secrets (Supabase > Edge Functions > Secrets), added by the founder: RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET.
// Supabase supplies SUPABASE_URL and the project's API keys by itself.

type Env = (name: string) => string | undefined;
type Res = { data?: any; error?: string; status: number };

const RAZORPAY = "https://api.razorpay.com/v1";
const ORIGINS = /^https:\/\/(www\.)?rentilla\.in$|^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/;

export async function handle(req: Request, env: Env): Promise<Response> {
  const origin = req.headers.get("origin") || "";
  const cors: Record<string, string> = {
    "Access-Control-Allow-Origin": ORIGINS.test(origin) ? origin : "https://rentilla.in",
    "Access-Control-Allow-Headers": "authorization, x-client-info, apikey, content-type",
    "Access-Control-Allow-Methods": "POST, OPTIONS",
    "Vary": "Origin",
  };
  const out = (body: unknown, status = 200) =>
    new Response(JSON.stringify(body), { status, headers: { ...cors, "Content-Type": "application/json" } });
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: cors });
  if (req.method !== "POST") return out({ error: "Use POST" }, 405);

  const url = (env("SUPABASE_URL") || "").replace(/\/$/, "");
  const pub = projectKey(env, "PUBLISHABLE"), sec = projectKey(env, "SECRET");
  if (!url || !pub || !sec) return out({ error: "The function can't see the Supabase project settings" }, 500);
  const jwt = (req.headers.get("authorization") || "").replace(/^Bearer\s+/i, "").trim();
  if (jwt.split(".").length !== 3) return out({ error: "Please log in again" }, 401);
  let body: any;
  try { body = await req.json(); } catch { return out({ error: "Bad request" }, 400); }

  // Supabase checks the login. The team (public.is_admin(): the email is in public.admins) may do everything below.
  // A customer logged in on rentilla.in/profile/ with their mobile number may only start autopay on their own order,
  // and only once public.my_autopay_check() agrees: delivered, first payment recorded, no deposit/discount request waiting.
  const me = await rpc(url, "is_admin", {}, pub, jwt);
  if (me.status === 401) return out({ error: "Please log in again" }, 401);
  if (me.error) return out({ error: "Couldn't check the login (" + me.error + ")" }, 503);
  let who: string;
  if (me.data === true) {
    who = emailOf(jwt);
  } else {
    if (body.action !== "create") return out({ error: "Only the Rentilla team can manage autopay" }, 403);
    const mine = await rpc(url, "my_autopay_check", { p_code: String(body.code || "").trim().toUpperCase() }, pub, jwt);
    if (mine.status === 401) return out({ error: "Please log in again" }, 401);
    if (mine.error || !mine.data || mine.data.ok !== true) return out({ error: mine.error || "Autopay can't start yet" }, 403);
    who = "customer " + String(mine.data.phone || "");
    body.count = 24;                     // customers always approve 24 monthly debits, like the dashboard's default
  }
  const keyId = env("RAZORPAY_KEY_ID") || "", keySecret = env("RAZORPAY_KEY_SECRET") || "";
  const mode = keyId.startsWith("rzp_live_") ? "live" : keyId.startsWith("rzp_test_") ? "test" : "";
  const db = (fn: string, args: Record<string, unknown>) => rpc(url, fn, args, sec, null);
  const rzp = (method: string, path: string, data?: unknown) => razorpay(method, path, data, keyId, keySecret);

  if (body.action === "status") {
    let keysWork = false, problem = "";
    if (mode && keySecret) { const t = await rzp("GET", "/plans?count=1"); keysWork = !t.error; problem = t.error || ""; }
    return out({ ok: true, mode: mode || null, keys: !!(keyId && keySecret), keys_work: keysWork, problem,
                 webhook_secret: (env("RAZORPAY_WEBHOOK_SECRET") || "").length >= 12 });
  }
  if (!mode || !keySecret) {
    return out({ error: "Razorpay isn't connected yet: add RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET in Supabase > Edge Functions > Secrets" }, 400);
  }
  const code = String(body.code || "").trim().toUpperCase();
  if (!/^RNT-[A-Z0-9]{6}$/.test(code)) return out({ error: "Order number missing" }, 400);

  if (body.action === "create") {
    const count = Math.round(Number(body.count) || 24);
    const prep = await db("autopay_prepare", { p_code: code, p_count: count, p_mode: mode });
    if (prep.error) return out({ error: prep.error }, 400);
    const P = prep.data;
    let plan: string = P.plan_id;
    if (!plan) {                         // one plan per monthly amount, reused for every order with that rent
      const r = await rzp("POST", "/plans", {
        period: "monthly", interval: 1,
        item: { name: `Rentilla rent ${inr(P.amount)} a month`, amount: P.amount * 100, currency: "INR",
                description: "Monthly rent for furniture and appliances rented from Rentilla" },
        notes: { source: "rentilla.in autopay" },
      });
      if (r.error) return out({ error: "Razorpay: " + r.error }, 502);
      plan = r.data.id;
    }
    const startAt = istUnix(P.first_debit, 9);                 // first debit: 9 am India time on the next due date
    const expireBy = Math.min(startAt - 86400, Math.floor(Date.now() / 1000) + 7 * 86400);   // approve within a week, and a day before
    const s = await rzp("POST", "/subscriptions", {
      plan_id: plan, total_count: count, quantity: 1, customer_notify: false, start_at: startAt, expire_by: expireBy,
      notes: { order: code, rentilla_order_id: P.order_id },
    });
    if (s.error) return out({ error: "Razorpay: " + s.error }, 502);
    const saved = await db("autopay_created", {
      p_order: P.order_id, p_mode: mode, p_plan: plan, p_amount: P.amount, p_count: count, p_first: P.first_debit,
      p_sub: pick(s.data, ["id", "status", "short_url", "expire_by", "charge_at", "start_at"]), p_by: who,
    });
    if (saved.error) {                   // never leave a link out there that our records don't know about
      await rzp("POST", `/subscriptions/${encodeURIComponent(s.data.id)}/cancel`, { cancel_at_cycle_end: 0 });
      return out({ error: saved.error }, 500);
    }
    return out(saved.data);
  }

  if (body.action === "cancel" || body.action === "refresh") {
    const g = await db("autopay_get", { p_code: code });
    if (g.error) return out({ error: g.error }, 400);
    const A = g.data;
    if (A.mode !== mode) return out({ error: `This autopay was made with Razorpay ${A.mode} keys, but the function now has ${mode} keys` }, 400);
    const sid = encodeURIComponent(A.subscription_id);
    if (body.action === "cancel") {
      let c = await rzp("POST", `/subscriptions/${sid}/cancel`, { cancel_at_cycle_end: 0 });
      if (c.error) {                     // already over at Razorpay? then only our record needs to catch up
        const f = await rzp("GET", `/subscriptions/${sid}`);
        if (f.error || !["cancelled", "completed", "expired"].includes(f.data.status)) return out({ error: "Razorpay: " + c.error }, 502);
        c = f;
      }
      const r = await db("autopay_sync", { p_id: A.id, p_sub: subOf(c.data), p_paid: [],
                                           p_reason: String(body.reason || "Cancelled by the team").slice(0, 200), p_by: who });
      return r.error ? out({ error: r.error }, 500) : out(r.data);
    }
    const f = await rzp("GET", `/subscriptions/${sid}`);
    if (f.error) return out({ error: "Razorpay: " + f.error }, 502);
    const inv = await rzp("GET", `/invoices?subscription_id=${sid}&count=100`);
    const paid = inv.error ? [] : (inv.data.items || [])
      .filter((i: any) => i.status === "paid" && i.payment_id && i.billing_start)
      .map((i: any) => ({ id: i.payment_id, amount: i.amount_paid || i.amount, paid_at: i.paid_at, method: f.data.payment_method || null }));
    const r = await db("autopay_sync", { p_id: A.id, p_sub: subOf(f.data), p_paid: paid, p_reason: null, p_by: who });
    return r.error ? out({ error: r.error }, 500) : out({ ...r.data, invoices_checked: !inv.error });
  }
  return out({ error: "Unknown action" }, 400);
}

// the project's own keys: new-style (sb_publishable_ / sb_secret_) if the project has them, else the legacy anon / service_role
function projectKey(env: Env, kind: "PUBLISHABLE" | "SECRET"): string {
  try { const all = JSON.parse(env(`SUPABASE_${kind}_KEYS`) || "{}"); if (all.default) return all.default; } catch { /* legacy keys */ }
  return env(kind === "SECRET" ? "SUPABASE_SERVICE_ROLE_KEY" : "SUPABASE_ANON_KEY") || "";
}

async function rpc(url: string, fn: string, args: Record<string, unknown>, apikey: string, jwt: string | null): Promise<Res> {
  const headers: Record<string, string> = { apikey, "Content-Type": "application/json" };
  const bearer = jwt || (apikey.startsWith("eyJ") ? apikey : "");    // new sb_ keys go in apikey only
  if (bearer) headers.Authorization = "Bearer " + bearer;
  try {
    const r = await fetch(`${url}/rest/v1/rpc/${fn}`, { method: "POST", headers, body: JSON.stringify(args) });
    const t = await r.text();
    let j: any = null;
    try { j = t ? JSON.parse(t) : null; } catch { j = t; }
    if (!r.ok) return { error: (j && (j.message || j.msg || j.error)) || `Database error ${r.status}`, status: r.status };
    return { data: j, status: r.status };
  } catch (e) {
    return { error: "Couldn't reach the database (" + (e as Error).message + ")", status: 503 };
  }
}

async function razorpay(method: string, path: string, data: unknown, id: string, secret: string): Promise<Res> {
  try {
    const r = await fetch(RAZORPAY + path, {
      method,
      headers: { Authorization: "Basic " + btoa(id + ":" + secret), "Content-Type": "application/json" },
      body: data === undefined ? undefined : JSON.stringify(data),
    });
    const j: any = await r.json().catch(() => ({}));
    if (!r.ok) return { error: (j.error && (j.error.description || j.error.code)) || `HTTP ${r.status}`, status: r.status };
    return { data: j, status: r.status };
  } catch (e) {
    return { error: "couldn't reach Razorpay (" + (e as Error).message + ")", status: 503 };
  }
}

const pick = (o: any, keys: string[]) => Object.fromEntries(keys.filter((k) => o && o[k] !== undefined).map((k) => [k, o[k]]));
const subOf = (s: any) => pick(s, ["id", "status", "payment_method", "charge_at", "paid_count", "ended_at"]);
const inr = (n: number) => "₹" + Math.round(n).toLocaleString("en-IN");
const istUnix = (day: string, hour: number) => Math.floor(Date.parse(`${day}T${String(hour).padStart(2, "0")}:00:00+05:30`) / 1000);

function emailOf(jwt: string): string {           // for the record only; the login itself was checked by Supabase above
  try {
    const p = jwt.split(".")[1].replace(/-/g, "+").replace(/_/g, "/");
    return String(JSON.parse(atob(p + "=".repeat((4 - p.length % 4) % 4))).email || "").toLowerCase();
  } catch { return ""; }
}

// @ts-ignore: Deno is the Supabase Edge runtime (absent when the tests import this file)
if (typeof Deno !== "undefined") Deno.serve((req: Request) => handle(req, (k: string) => Deno.env.get(k)));
