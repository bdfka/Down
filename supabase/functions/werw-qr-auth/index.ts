import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "npm:@supabase/supabase-js@2";

const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
  "Access-Control-Allow-Methods": "POST, OPTIONS",
  "Content-Type": "application/json",
  "Cache-Control": "no-store"
};
const reply = (data: unknown, status = 200) =>
  new Response(JSON.stringify(data), { status, headers: cors });
const sha256 = async (value: string) => {
  const digest = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return [...new Uint8Array(digest)].map((b) => b.toString(16).padStart(2, "0")).join("");
};
const randomHex = (length = 32) => {
  const bytes = crypto.getRandomValues(new Uint8Array(length));
  return [...bytes].map((b) => b.toString(16).padStart(2, "0")).join("");
};
const validId = (v: unknown) => /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(String(v ?? ""));
Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (req.method !== "POST") return reply({ error: "METHOD_NOT_ALLOWED" }, 405);
  const url = Deno.env.get("SUPABASE_URL");
  const serviceKey = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY");
  if (!url || !serviceKey) return reply({ error: "SERVER_NOT_CONFIGURED" }, 500);
  const db = createClient(url, serviceKey, { auth: { persistSession: false, autoRefreshToken: false } });
  let body: Record<string, unknown>;
  try { body = await req.json(); } catch { return reply({ error: "INVALID_JSON" }, 400); }
  const action = String(body.action ?? "");
  const id = String(body.id ?? "");
  const secret = String(body.secret ?? "");
  if (!["create", "inspect", "approve", "status", "cancel", "consume", "renew"].includes(action)) return reply({ error: "UNKNOWN_ACTION" }, 400);

  try {
    if (action === "create") {
      // Prefer proxy-controlled client IP headers. If X-Forwarded-For is the
      // only available value, use its last hop (the proxy-appended address).
      const ipHeader = req.headers.get("cf-connecting-ip")
        ?? req.headers.get("x-real-ip")
        ?? req.headers.get("x-forwarded-for")
        ?? "unknown";
      const ip = ipHeader.split(",").pop()?.trim() || "unknown";
      const ipHash = await sha256(ip + ":" + (Deno.env.get("QR_RATE_SALT") ?? serviceKey));
      const since = new Date(Date.now() - 10 * 60 * 1000).toISOString();
      const { count, error: rateLimitError } = await db.from("werw_qr_logins")
        .select("id", { count: "exact", head: true }).eq("ip_hash", ipHash).gt("created_at", since);
      if (rateLimitError) throw rateLimitError;
      if ((count ?? 0) >= 8) return reply({ error: "RATE_LIMITED" }, 429);
      const { error: cleanupError } = await db.from("werw_qr_logins")
        .delete().lt("expires_at", new Date().toISOString());
      if (cleanupError) console.warn("QR cleanup failed:", cleanupError.message);
      const scanSecret = randomHex(32);
      const device = String(body.device ?? "Новое устройство").replace(/[<>]/g, "").slice(0, 100) || "Новое устройство";
      const expiresAt = new Date(Date.now() + 3 * 60 * 1000).toISOString();
      const { data, error } = await db.from("werw_qr_logins").insert({
        secret_hash: await sha256(scanSecret), ip_hash: ipHash, device_label: device, expires_at: expiresAt
      }).select("id,expires_at").single();
      if (error) throw error;
      return reply({ id: data.id, secret: scanSecret, expires_at: data.expires_at });
    }

    if (!validId(id) || !/^[a-f0-9]{64}$/i.test(secret)) return reply({ error: "INVALID_REQUEST" }, 400);
    const secretHash = await sha256(secret);
    const { data: row, error: readError } = await db.from("werw_qr_logins")
      .select("id,secret_hash,device_label,status,approved_user_id,token_hash,consumed_at,expires_at")
      .eq("id", id).maybeSingle();
    if (readError) throw readError;
    if (!row || row.secret_hash !== secretHash) return reply({ error: "QR_NOT_FOUND" }, 404);
    if (new Date(row.expires_at).getTime() <= Date.now()) return reply({ status: "expired" });

    if (action === "inspect") return reply({ status: row.status, device: row.device_label, expires_at: row.expires_at });

    if (action === "cancel") {
      await db.from("werw_qr_logins").update({ status: "cancelled", token_hash: null })
        .eq("id", id).eq("status", "pending");
      return reply({ status: "cancelled" });
    }

    if (action === "approve") {
      const auth = req.headers.get("Authorization") ?? "";
      const accessToken = auth.replace(/^Bearer\s+/i, "");
      if (!accessToken || accessToken === auth) return reply({ error: "AUTH_REQUIRED" }, 401);
      // Validate the phone's user token with the public Auth API key, while
      // keeping the service-role client exclusively for privileged DB work.
      const authClient = createClient(url, Deno.env.get("SUPABASE_ANON_KEY") ?? serviceKey, {
        auth: { persistSession: false, autoRefreshToken: false }
      });
      const { data: authData, error: authError } = await authClient.auth.getUser(accessToken);
      const user = authData?.user;
      if (authError || !user || !user.email) {
        console.warn("QR approval rejected: invalid user session", authError?.message ?? "user/email missing");
        return reply({ error: "INVALID_SESSION" }, 401);
      }
      if (row.status !== "pending") return reply({ error: "REQUEST_NOT_PENDING" }, 409);
      const { data: profile } = await db.from("profiles").select("is_banned,username").eq("id", user.id).maybeSingle();
      if (profile?.is_banned) return reply({ error: "ACCOUNT_BANNED" }, 403);
      const { data: linkData, error: linkError } = await db.auth.admin.generateLink({ type: "magiclink", email: user.email });
      if (linkError || !linkData?.properties?.hashed_token) {
        console.error("QR magic link generation failed", linkError);
        return reply({ error: "LOGIN_TOKEN_FAILED" }, 500);
      }
      const { data: updated, error: updateError } = await db.from("werw_qr_logins")
        .update({ status: "approved", approved_user_id: user.id, token_hash: linkData.properties.hashed_token })
        .eq("id", id).eq("status", "pending").gt("expires_at", new Date().toISOString())
        .select("id").maybeSingle();
      if (updateError) throw updateError;
      if (!updated) return reply({ error: "REQUEST_EXPIRED_OR_USED" }, 409);
      return reply({ status: "approved", username: profile?.username ?? "" });
    }

    if (action === "renew") {
      if (row.status !== "approved" || row.consumed_at || !row.approved_user_id) {
        return reply({ error: "REQUEST_NOT_RENEWABLE" }, 409);
      }
      const { data: account, error: accountError } = await db.auth.admin.getUserById(row.approved_user_id);
      if (accountError || !account?.user?.email) {
        console.error("QR token renewal could not load approved account", accountError);
        return reply({ error: "APPROVED_ACCOUNT_NOT_FOUND" }, 404);
      }
      const { data: profile } = await db.from("profiles").select("is_banned").eq("id", row.approved_user_id).maybeSingle();
      if (profile?.is_banned) return reply({ error: "ACCOUNT_BANNED" }, 403);
      const { data: linkData, error: linkError } = await db.auth.admin.generateLink({
        type: "magiclink", email: account.user.email
      });
      if (linkError || !linkData?.properties?.hashed_token) {
        console.error("QR magic link renewal failed", linkError);
        return reply({ error: "LOGIN_TOKEN_RENEWAL_FAILED" }, 500);
      }
      const { data: renewed, error: renewError } = await db.from("werw_qr_logins")
        .update({ token_hash: linkData.properties.hashed_token })
        .eq("id", id).eq("status", "approved").is("consumed_at", null)
        .gt("expires_at", new Date().toISOString()).select("id").maybeSingle();
      if (renewError) throw renewError;
      if (!renewed) return reply({ error: "REQUEST_EXPIRED_OR_USED" }, 409);
      return reply({ status: "approved", token_hash: linkData.properties.hashed_token, type: "magiclink" });
    }

    if (action === "consume") {
      if (row.status !== "approved") return reply({ error: "REQUEST_NOT_APPROVED" }, 409);
      if (row.consumed_at) return reply({ status: "consumed" });
      const { data: consumed, error: consumeError } = await db.from("werw_qr_logins")
        .update({ consumed_at: new Date().toISOString() })
        .eq("id", id).eq("status", "approved").is("consumed_at", null)
        .select("id").maybeSingle();
      if (consumeError) throw consumeError;
      return reply({ status: consumed ? "consumed" : "already_consumed" });
    }

    if (action === "status") {
      if (row.status !== "approved") return reply({ status: row.status });
      if (row.consumed_at) return reply({ status: "consumed" });
      if (!row.token_hash) return reply({ error: "LOGIN_TOKEN_MISSING" }, 500);
      // Do not consume the one-time token until the client confirms verifyOtp succeeded.
      return reply({ status: "approved", token_hash: row.token_hash, type: "magiclink" });
    }
    return reply({ error: "UNKNOWN_ACTION" }, 400);
  } catch (error) {
    console.error("werw-qr-auth", error);
    return reply({ error: "INTERNAL_ERROR" }, 500);
  }
});
