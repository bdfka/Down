import "jsr:@supabase/functions-js/edge-runtime.d.ts";
import { createClient } from "npm:@supabase/supabase-js@2";

const SUPABASE_URL = Deno.env.get("SUPABASE_URL") ?? "";
const SERVICE = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY") ?? "";
const API_BASE = SUPABASE_URL + "/functions/v1/justus-bot-api";
const cors = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Headers": "authorization, apikey, content-type, x-client-info",
  "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
  "Content-Type": "application/json; charset=utf-8",
};
const db = createClient(SUPABASE_URL, SERVICE, { auth: { persistSession: false, autoRefreshToken: false } });
const json = (body: unknown, status = 200) => new Response(JSON.stringify(body), { status, headers: cors });
const apiOk = (result: unknown) => json({ ok: true, result });
const apiError = (description: string, code = 400) => json({ ok: false, error_code: code, description }, code);
const hex = (bytes: Uint8Array) => [...bytes].map(x => x.toString(16).padStart(2, "0")).join("");
const hash = async (value: string) => hex(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value))));
const randomToken = () => "JUS_" + hex(crypto.getRandomValues(new Uint8Array(32))).toUpperCase();
const bearer = (req: Request) => (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "").trim();
const safeText = (value: unknown, max = 10000) => String(value ?? "").trim().slice(0, max);
const isUuid = (v: string) => /^[0-9a-f]{8}-[0-9a-f]{4}-[1-8][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(v);
const ownerFromRequest = async (req: Request) => {
  const token = bearer(req);
  if (!token || !SUPABASE_URL || !SERVICE) return null;
  const { data, error } = await db.auth.getUser(token);
  return error || !data.user ? null : data.user;
};
const ownerCanUse = async (ownerId: string) => {
  const { data: profile, error } = await db.from("profiles").select("username,is_banned").eq("id", ownerId).maybeSingle();
  if (error || !profile || profile.is_banned) return false;
  const { data: control, error: controlError } = await db.from("justus_app_control").select("maintenance_enabled").eq("singleton", true).maybeSingle();
  if (controlError || !control) return false;
  if (!control.maintenance_enabled || String(profile.username).toLowerCase() === "bdfka") return true;
  const { data: bypass } = await db.from("justus_maintenance_bypass").select("user_id").eq("user_id", ownerId).maybeSingle();
  return !!bypass;
};
const tokenForBot = async (botId: string) => {
  const token = randomToken();
  const { error } = await db.from("justus_bot_api_tokens").insert({ bot_id: botId, token_hash: await hash(token) });
  if (error) throw error;
  return token;
};
const botOwnedBy = async (botId: string, ownerId: string) => {
  const { data, error } = await db.from("down_bots").select("id,owner_id,username,display_name,description,code,is_active,is_banned,bot_user_id").eq("id", botId).eq("owner_id", ownerId).maybeSingle();
  if (error) throw error;
  return data;
};
const deliverWebhook = async (botId: string, update: Record<string, unknown>) => {
  const { data: cfg } = await db.from("justus_bot_api_settings").select("webhook_url,webhook_secret").eq("bot_id", botId).maybeSingle();
  if (!cfg?.webhook_url) return;
  try {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), 4500);
    const response = await fetch(cfg.webhook_url, {
      method: "POST",
      headers: { "Content-Type": "application/json", ...(cfg.webhook_secret ? { "X-JustUs-Bot-Api-Secret-Token": cfg.webhook_secret } : {}) },
      body: JSON.stringify(update),
      signal: controller.signal, redirect: "error",
    });
    clearTimeout(timeout);
    if (!response.ok) console.warn("Bot webhook returned", response.status, "for bot", botId);
  } catch (error) {
    console.warn("Bot webhook delivery failed for", botId, error);
  }
};
const conversationForBot = async (botUserId: string, chatId: string) => {
  if (!isUuid(chatId)) return null;
  const [{ data: chat, error: chatError }, { data: member, error: memberError }] = await Promise.all([
    db.from("conversations").select("id,type,title,username,owner_id").eq("id", chatId).maybeSingle(),
    db.from("conversation_members").select("user_id").eq("conversation_id", chatId).eq("user_id", botUserId).maybeSingle(),
  ]);
  if (chatError || memberError) throw chatError || memberError;
  return chat && member ? chat : null;
};
const apiMethod = async (req: Request, method: string, bot: Record<string, any>) => {
  const botId = String(bot.id), botUserId = String(bot.bot_user_id || "");
  if (!botUserId) return apiError("Bot profile is not ready", 409);
  const { data: rateAllowed, error: rateError } = await db.rpc("justus_bot_api_rate_limit", { p_bot_id: botId, p_limit: 60, p_window_seconds: 60 });
  if (rateError || rateAllowed !== true) return apiError("Too many requests. Try again later.", 429);
  let body: Record<string, any> = {};
  let file: File | null = null;
  const contentType = req.headers.get("content-type") || "";
  if (contentType.includes("multipart/form-data") || contentType.includes("application/x-www-form-urlencoded")) {
    const form = await req.formData();
    for (const [key, value] of form.entries()) {
      if (value instanceof File) {
        if (["photo", "document", "video", "audio", "voice", "sticker", "animation"].includes(key)) file = value;
      } else body[key] = value;
    }
  } else if (req.method !== "GET") {
    try { body = await req.json(); } catch { body = {}; }
  } else {
    const url = new URL(req.url);
    url.searchParams.forEach((value, key) => body[key] = value);
  }

  if (method === "getMe") return apiOk({ id: botUserId, is_bot: true, username: bot.username, first_name: bot.display_name, can_join_groups: true, can_read_all_group_messages: true, supports_inline_queries: false });
  if (method === "getFile") {
    const fileId = safeText(body.file_id, 180);
    if (fileId.startsWith(botUserId + "/") && !fileId.includes("..")) {
      const publicUrl = db.storage.from("down-stickers").getPublicUrl(fileId).data.publicUrl;
      return apiOk({ file_id: fileId, file_unique_id: fileId, file_path: publicUrl, expires_in: 0 });
    }
    if (!isUuid(fileId)) return apiError("Valid file_id is required");
    const { data: attachment, error } = await db.from("attachments").select("id,storage_path,file_name,mime_type,size_bytes").eq("id", fileId).eq("owner_id", botUserId).maybeSingle();
    if (error || !attachment) return apiError("File not found or not owned by this bot", 404);
    const { data: signed, error: signedError } = await db.storage.from("down-files").createSignedUrl(attachment.storage_path, 300);
    if (signedError || !signed?.signedUrl) return apiError("Could not create file URL", 500);
    return apiOk({ file_id: attachment.id, file_unique_id: attachment.id, file_size: attachment.size_bytes, file_name: attachment.file_name, mime_type: attachment.mime_type, file_path: signed.signedUrl, expires_in: 300 });
  }
  if (method === "getUpdates") {
    const offset = Math.max(0, Number(body.offset) || 0), limit = Math.max(1, Math.min(100, Number(body.limit) || 100));
    if (offset > 0) {
      const { error } = await db.from("justus_bot_api_updates").update({ acknowledged_at: new Date().toISOString() }).eq("bot_id", botId).is("acknowledged_at", null).lt("update_id", offset);
      if (error) return apiError("Could not acknowledge updates", 500);
    }
    const { data: cfg } = await db.from("justus_bot_api_settings").select("webhook_url").eq("bot_id", botId).maybeSingle();
    if (cfg?.webhook_url) return apiError("Conflict: getUpdates is unavailable while a webhook is configured", 409);
    const { data, error } = await db.from("justus_bot_api_updates").select("update_id,payload").eq("bot_id", botId).is("acknowledged_at", null).gt("update_id", offset).order("update_id", { ascending: true }).limit(limit);
    if (error) return apiError("Could not read updates", 500);
    return apiOk((data || []).map(x => ({ update_id: x.update_id, ...(x.payload || {}) })));
  }
  if (method === "setWebhook") {
    const webhook = safeText(body.url, 2000);
    let parsed: URL;
    try { parsed = new URL(webhook); } catch { return apiError("A valid HTTPS webhook URL is required"); }
    const host = parsed.hostname.toLowerCase();
    if (parsed.protocol !== "https:" || parsed.username || parsed.password || host === "localhost" || host.endsWith(".localhost") || host.endsWith(".local") || host.endsWith(".internal") || host.endsWith(".test") || host.endsWith(".invalid") || host.endsWith(".example") || /^\d{1,3}(\.\d{1,3}){3}$/.test(host) || host.includes(":")) return apiError("Webhook URL must use a public HTTPS hostname");
    const secret = safeText(body.secret_token, 256);
    if (secret && !/^[A-Za-z0-9_-]{1,256}$/.test(secret)) return apiError("secret_token may contain only A-Z, a-z, 0-9, _ and -");
    const { error } = await db.from("justus_bot_api_settings").upsert({ bot_id: botId, webhook_url: parsed.href, webhook_secret: secret || null, updated_at: new Date().toISOString() }, { onConflict: "bot_id" });
    if (error) return apiError("Could not set webhook", 500);
    return apiOk(true);
  }
  if (method === "deleteWebhook") {
    const { error } = await db.from("justus_bot_api_settings").upsert({ bot_id: botId, webhook_url: null, webhook_secret: null, updated_at: new Date().toISOString() }, { onConflict: "bot_id" });
    if (error) return apiError("Could not remove webhook", 500);
    return apiOk(true);
  }
  if (method === "getWebhookInfo") {
    const { data, error } = await db.from("justus_bot_api_settings").select("webhook_url,updated_at").eq("bot_id", botId).maybeSingle();
    if (error) return apiError("Could not read webhook settings", 500);
    return apiOk({ url: data?.webhook_url || "", has_custom_certificate: false, pending_update_count: 0, last_error_message: "" });
  }
  if (method === "setMyCommands") {
    const commands = Array.isArray(body.commands) ? body.commands.slice(0, 100) : [];
    if (commands.some((x: any) => !x || !/^[a-z0-9_]{1,32}$/.test(String(x.command || "")) || String(x.description || "").length > 256)) return apiError("Each command needs a 1–32 character command and description up to 256 characters");
    const { error } = await db.from("justus_bot_api_settings").upsert({ bot_id: botId, commands, updated_at: new Date().toISOString() }, { onConflict: "bot_id" });
    if (error) return apiError("Could not save commands", 500);
    return apiOk(true);
  }
  if (method === "getMyCommands") {
    const { data } = await db.from("justus_bot_api_settings").select("commands").eq("bot_id", botId).maybeSingle();
    return apiOk(data?.commands || []);
  }
  if (method === "getChat" || method === "getChatMember" || method === "getChatMemberCount" || method === "leaveChat" || method === "sendChatAction" || method === "sendMessage" || method === "editMessageText" || method === "deleteMessage" || method === "sendPhoto" || method === "sendDocument" || method === "sendVideo" || method === "sendAudio" || method === "sendVoice" || method === "sendAnimation" || method === "sendSticker") {
    const chatId = safeText(body.chat_id, 80);
    const chat = await conversationForBot(botUserId, chatId);
    if (!chat) return apiError("Bot is not a member of this chat or chat_id is invalid", 403);
    if (method === "getChat") return apiOk({ id: chat.id, type: chat.type === "dm" ? "private" : chat.type, title: chat.title || undefined, username: chat.username || undefined });
    if (method === "getChatMemberCount") {
      const { count, error } = await db.from("conversation_members").select("user_id", { count: "exact", head: true }).eq("conversation_id", chatId);
      if (error) return apiError("Could not read member count", 500);
      return apiOk(count || 0);
    }
    if (method === "leaveChat") {
      const { error } = await db.from("conversation_members").delete().eq("conversation_id", chatId).eq("user_id", botUserId);
      if (error) return apiError("Could not leave chat", 500);
      return apiOk(true);
    }
    if (method === "getChatMember") {
      const userId = safeText(body.user_id, 80);
      if (!isUuid(userId)) return apiError("A valid user_id is required");
      const { data: member } = await db.from("conversation_members").select("user_id,role").eq("conversation_id", chatId).eq("user_id", userId).maybeSingle();
      if (!member) return apiOk({ status: "left", user: { id: userId } });
      const { data: profile } = await db.from("profiles").select("id,username,display_name,is_bot,is_verified").eq("id", userId).maybeSingle();
      return apiOk({ status: member.role || "member", user: profile ? { id: profile.id, username: profile.username, first_name: profile.display_name, is_bot: !!profile.is_bot, is_verified: !!profile.is_verified } : { id: userId } });
    }
    if (method === "sendChatAction") return apiOk(true);
    if (method === "sendMessage") {
      const text = safeText(body.text, 10000);
      if (!text) return apiError("Message text is required");
      const { data: message, error } = await db.from("messages").insert({ conversation_id: chatId, sender_id: botUserId, body: text, kind: "text" }).select("id,created_at,body").single();
      if (error) return apiError("Could not send message", 500);
      return apiOk({ message_id: message.id, date: Math.floor(new Date(message.created_at).getTime() / 1000), chat: { id: chat.id, type: chat.type === "dm" ? "private" : chat.type }, from: { id: botUserId, is_bot: true, username: bot.username }, text: message.body });
    }
    if (method === "editMessageText") {
      const messageId = safeText(body.message_id, 80), text = safeText(body.text, 10000);
      if (!isUuid(messageId) || !text) return apiError("Valid message_id and text are required");
      const { data: message, error } = await db.from("messages").update({ body: text, edited_at: new Date().toISOString() }).eq("id", messageId).eq("conversation_id", chatId).eq("sender_id", botUserId).is("deleted_at", null).select("id,created_at,body").maybeSingle();
      if (error || !message) return apiError("Message not found or not owned by this bot", 404);
      return apiOk({ message_id: message.id, date: Math.floor(new Date(message.created_at).getTime() / 1000), chat: { id: chat.id, type: chat.type === "dm" ? "private" : chat.type }, from: { id: botUserId, is_bot: true, username: bot.username }, text: message.body, edit_date: Math.floor(Date.now() / 1000) });
    }
    if (method === "deleteMessage") {
      const messageId = safeText(body.message_id, 80);
      if (!isUuid(messageId)) return apiError("Valid message_id is required");
      const { data: message, error } = await db.from("messages").update({ deleted_at: new Date().toISOString() }).eq("id", messageId).eq("conversation_id", chatId).eq("sender_id", botUserId).is("deleted_at", null).select("id").maybeSingle();
      if (error || !message) return apiError("Message not found or not owned by this bot", 404);
      return apiOk(true);
    }
    const mimeAllowed: Record<string, string[]> = {
      sendPhoto: ["image/jpeg", "image/png", "image/webp", "image/gif"],
      sendDocument: ["application/pdf", "text/plain", "application/zip", "image/jpeg", "image/png", "image/webp"],
      sendVideo: ["video/mp4", "video/webm", "video/quicktime"],
      sendAudio: ["audio/webm", "audio/ogg", "audio/mpeg"],
      sendVoice: ["audio/webm", "audio/ogg", "audio/mpeg"],
      sendAnimation: ["image/gif", "image/webp"],
      sendSticker: ["image/png", "image/jpeg", "image/webp", "image/gif"],
    };
    if (!file) return apiError("Upload a file in the multipart field matching the method name");
    if (!mimeAllowed[method]?.includes(file.type)) return apiError("This media type is not allowed");
    const max = method === "sendSticker" ? 5 * 1024 * 1024 : 20 * 1024 * 1024;
    if (file.size < 1 || file.size > max) return apiError("File is empty or exceeds the size limit");
    const sticker = method === "sendSticker";
    const bucket = sticker ? "down-stickers" : "down-files";
    const cleanName = file.name.replace(/[^a-zA-Z0-9._-]/g, "_").slice(-100) || "upload.bin";
    const path = botUserId + "/" + crypto.randomUUID() + "-" + cleanName;
    const { error: uploadError } = await db.storage.from(bucket).upload(path, file, { contentType: file.type, upsert: false });
    if (uploadError) return apiError("Could not upload media", 500);
    if (sticker) {
      const publicUrl = db.storage.from(bucket).getPublicUrl(path).data.publicUrl;
      const bodyText = publicUrl + "|" + safeText(body.emoji, 16);
      const { data: message, error } = await db.from("messages").insert({ conversation_id: chatId, sender_id: botUserId, body: bodyText, kind: "sticker" }).select("id,created_at").single();
      if (error) return apiError("Could not send sticker", 500);
      return apiOk({ message_id: message.id, date: Math.floor(new Date(message.created_at).getTime() / 1000), chat: { id: chat.id }, sticker: { file_id: path, file_unique_id: path, width: 512, height: 512 } });
    }
    const kind = method === "sendPhoto" || method === "sendAnimation" ? "image" : method === "sendVoice" ? "voice" : "file";
    const { data: attachment, error: attachmentError } = await db.from("attachments").insert({ owner_id: botUserId, conversation_id: chatId, storage_path: path, file_name: cleanName, mime_type: file.type, size_bytes: file.size }).select("id").single();
    if (attachmentError) return apiError("Could not register media", 500);
    const { data: message, error } = await db.from("messages").insert({ conversation_id: chatId, sender_id: botUserId, body: safeText(body.caption, 10000), kind, attachment_id: attachment.id }).select("id,created_at").single();
    if (error) return apiError("Could not send media", 500);
    return apiOk({ message_id: message.id, date: Math.floor(new Date(message.created_at).getTime() / 1000), chat: { id: chat.id }, caption: safeText(body.caption, 10000), document: { file_id: attachment.id, file_name: cleanName, mime_type: file.type, file_size: file.size } });
  }
  if (method === "answerCallbackQuery") return apiOk(true);
  return apiError("Unknown method: " + method, 404);
};

const management = async (req: Request, body: Record<string, any>, owner: any) => {
  const ownerId = owner.id;
  const action = String(body.action || "");
  if (action === "create_bot") {
    const username = safeText(body.username, 20).toLowerCase();
    const displayName = safeText(body.display_name, 40);
    const description = safeText(body.description, 500);
    const code = safeText(body.code, 12000) || "{}";
    if (!/^[a-z0-9_]{3,20}bot$/.test(username) || !displayName) return json({ error: "Invalid bot username or name" }, 400);
    const [{ count: botCount }, { data: existingBot }, { data: existingProfile }] = await Promise.all([
      db.from("down_bots").select("id", { count: "exact", head: true }).eq("owner_id", ownerId),
      db.from("down_bots").select("id,owner_id,bot_user_id").eq("username", username).maybeSingle(),
      db.from("profiles").select("id,is_bot").eq("username", username).maybeSingle(),
    ]);
    if ((botCount || 0) >= 20 && !existingBot) return json({ error: "You can create up to 20 bots" }, 429);
    if (existingBot && existingBot.owner_id !== ownerId) return json({ error: "This username is already taken" }, 409);
    let row = existingBot;
    if (!row) {
      const { data: created, error: botError } = await db.from("down_bots").insert({ owner_id: ownerId, username, display_name: displayName, description, code, is_public: true, is_active: true, is_banned: false }).select("id,owner_id,bot_user_id").single();
      if (botError || !created) return json({ error: "Could not create bot" }, 500);
      row = created;
    }
    if (existingProfile && (!existingProfile.is_bot || !existingBot || existingBot.owner_id !== ownerId || (existingBot.bot_user_id && existingBot.bot_user_id !== existingProfile.id))) {
      if (!existingBot) await db.from("down_bots").delete().eq("id", row.id);
      return json({ error: "This username already belongs to a user" }, 409);
    }
    let botUserId = String(row.bot_user_id || existingProfile?.id || "");
    if (!botUserId) {
      const syntheticEmail = "bot-" + username + "-" + String(row.id).slice(0, 8) + "@bots.justus.invalid";
      const password = hex(crypto.getRandomValues(new Uint8Array(48)));
      const { data: authData, error: authError } = await db.auth.admin.createUser({ email: syntheticEmail, password, email_confirm: true, user_metadata: { username, display_name: displayName, bot: true } });
      if (authError || !authData.user) {
        if (!existingBot) await db.from("down_bots").delete().eq("id", row.id);
        return json({ error: "Could not create bot profile" }, 500);
      }
      botUserId = authData.user.id;
      await db.from("wallet_accounts").update({ balance: 0 }).eq("user_id", botUserId);
      const { data: news } = await db.from("conversations").select("id").eq("username", "werw_news").maybeSingle();
      if (news?.id) await db.from("conversation_members").delete().eq("conversation_id", news.id).eq("user_id", botUserId);
    }
    const { error: profileError } = await db.from("profiles").update({ is_bot: true, display_name: displayName }).eq("id", botUserId);
    if (profileError) return json({ error: "Could not initialize bot profile" }, 500);
    const { error: linkError } = await db.from("down_bots").update({ bot_user_id: botUserId, display_name: displayName, description, code, is_active: true, is_public: true }).eq("id", row.id).eq("owner_id", ownerId);
    if (linkError) return json({ error: "Could not link bot profile" }, 500);
    await db.from("justus_bot_api_tokens").update({ revoked_at: new Date().toISOString() }).eq("bot_id", row.id).is("revoked_at", null);
    const token = await tokenForBot(row.id);
    await db.from("justus_bot_api_settings").upsert({ bot_id: row.id, commands: [{ command: "start", description: "Start the bot" }, { command: "help", description: "Show help" }] }, { onConflict: "bot_id" });
    return json({ ok: true, bot: { id: row.id, bot_user_id: botUserId, username, display_name: displayName, api_enabled: true }, token, api_url: API_BASE + "/bot" });
  }
  if (action === "ingest_update") {
    const chatId = safeText(body.conversation_id, 80), messageId = safeText(body.message_id, 80);
    if (!isUuid(chatId) || !isUuid(messageId)) return json({ error: "Invalid chat or message id" }, 400);
    const { data: message, error: messageError } = await db.from("messages").select("id,conversation_id,sender_id,body,kind,created_at").eq("id", messageId).eq("conversation_id", chatId).eq("sender_id", ownerId).maybeSingle();
    if (messageError || !message || message.kind !== "text") return json({ error: "Message not found" }, 404);
    const { data: senderProfile } = await db.from("profiles").select("id,username,display_name").eq("id", ownerId).maybeSingle();
    const { data: members, error: memberError } = await db.from("conversation_members").select("user_id").eq("conversation_id", chatId);
    if (memberError) return json({ error: "Could not inspect chat members" }, 500);
    const ids = (members || []).map((x: any) => x.user_id);
    const { data: bots, error: botsError } = await db.from("down_bots").select("id,username,bot_user_id,is_active,is_banned").in("bot_user_id", ids).eq("is_active", true).eq("is_banned", false);
    if (botsError) return json({ error: "Could not resolve chat bot" }, 500);
    const targetBots = (bots || []).filter((x: any) => x.bot_user_id !== ownerId);
    for (const target of targetBots) {
      const payload = {
        message: {
          message_id: message.id,
          date: Math.floor(new Date(message.created_at).getTime() / 1000),
          chat: { id: chatId, type: "private" },
          from: { id: ownerId, username: senderProfile?.username || "user", first_name: senderProfile?.display_name || senderProfile?.username || "User", is_bot: false },
          text: message.body,
        },
      };
      const { data: update, error } = await db.from("justus_bot_api_updates").insert({ bot_id: target.id, chat_id: chatId, payload }).select("update_id").single();
      if (error) continue;
      await deliverWebhook(target.id, { update_id: update.update_id, ...payload });
    }
    return json({ ok: true });
  }
  const botId = safeText(body.bot_id, 80);
  if (!isUuid(botId)) return json({ error: "A valid bot_id is required" }, 400);
  const bot = await botOwnedBy(botId, ownerId);
  if (!bot) return json({ error: "Bot not found or access denied" }, 404);
  if (action === "rotate_token") {
    await db.from("justus_bot_api_tokens").update({ revoked_at: new Date().toISOString() }).eq("bot_id", botId).is("revoked_at", null);
    const token = await tokenForBot(botId);
    return json({ ok: true, token, api_url: API_BASE + "/bot" });
  }
  if (action === "revoke_token") {
    const { error } = await db.from("justus_bot_api_tokens").update({ revoked_at: new Date().toISOString() }).eq("bot_id", botId).is("revoked_at", null);
    if (error) return json({ error: "Could not revoke token" }, 500);
    return json({ ok: true });
  }
  if (action === "deactivate_bot") {
    const { error } = await db.from("down_bots").update({ is_active: false, is_public: false }).eq("id", botId).eq("owner_id", ownerId);
    if (error) return json({ error: "Could not deactivate bot" }, 500);
    await db.from("justus_bot_api_tokens").update({ revoked_at: new Date().toISOString() }).eq("bot_id", botId).is("revoked_at", null);
    return json({ ok: true });
  }
  if (action === "update_bot") {
    const patch: Record<string, unknown> = {};
    if (typeof body.display_name === "string") patch.display_name = safeText(body.display_name, 40) || bot.display_name;
    if (typeof body.description === "string") patch.description = safeText(body.description, 500);
    if (typeof body.code === "string") {
      try { const parsed = JSON.parse(body.code); if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) throw new Error(); }
      catch { return json({ error: "Bot code must be a JSON object" }, 400); }
      patch.code = safeText(body.code, 12000);
    }
    const { error } = await db.from("down_bots").update(patch).eq("id", botId).eq("owner_id", ownerId);
    if (error) return json({ error: "Could not update bot" }, 500);
    if (patch.display_name) await db.from("profiles").update({ display_name: patch.display_name }).eq("id", bot.bot_user_id);
    return json({ ok: true });
  }
  return json({ error: "Unknown management action" }, 400);
};

Deno.serve(async (req: Request) => {
  if (req.method === "OPTIONS") return new Response("ok", { headers: cors });
  if (!SUPABASE_URL || !SERVICE) return json({ error: "Bot API is not configured" }, 500);
  const url = new URL(req.url);
  const parts = url.pathname.split("/").filter(Boolean);
  const apiIndex = parts.lastIndexOf("justus-bot-api");
  const suffix = apiIndex >= 0 ? parts.slice(apiIndex + 1) : [];
  if (suffix[0] === "bot") {
    if (!["POST", "GET"].includes(req.method)) return apiError("Method not allowed", 405);
    const token = bearer(req);
    if (!token.startsWith("JUS_")) return apiError("Bot token required", 401);
    const { data: tokenRow, error: tokenError } = await db.from("justus_bot_api_tokens").select("id,bot_id").eq("token_hash", await hash(token)).is("revoked_at", null).maybeSingle();
    if (tokenError || !tokenRow) return apiError("Invalid or revoked bot token", 401);
    const { data: bot, error: botError } = await db.from("down_bots").select("id,owner_id,username,display_name,is_active,is_banned,bot_user_id").eq("id", tokenRow.bot_id).maybeSingle();
    if (botError || !bot || !bot.is_active || bot.is_banned) return apiError("Bot is disabled or banned", 403);
    if (!await ownerCanUse(String(bot.owner_id))) return apiError("Bot owner account is restricted", 403);
    await db.from("justus_bot_api_tokens").update({ last_used_at: new Date().toISOString() }).eq("id", tokenRow.id);
    const method = suffix[1] || "";
    return await apiMethod(req, method, bot);
  }
  if (req.method !== "POST") return json({ error: "POST required" }, 405);
  const owner = await ownerFromRequest(req);
  if (!owner) return json({ error: "Valid JustUs session required" }, 401);
  if (!await ownerCanUse(owner.id)) return json({ error: "Account access is restricted" }, 403);
  let body: Record<string, any>;
  try { body = await req.json(); } catch { return json({ error: "Invalid JSON" }, 400); }
  return await management(req, body, owner);
});
