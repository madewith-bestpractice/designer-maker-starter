// A small API for your app, running on Cloudflare Workers.
//
//   GET  /api/health        -> { ok: true }
//   GET  /api/notes         -> latest 50 notes from the D1 database
//   POST /api/notes         -> add a note: { "body": "text" }
//   PUT  /api/files/:key    -> store a file in R2 (send the file as the request body)
//   GET  /api/files/:key    -> read a file back
//
// Writing (POST and PUT) needs a password called WRITE_TOKEN, sent as
// "Authorization: Bearer <token>". Set it with:  npx wrangler secret put WRITE_TOKEN
// For local testing, put WRITE_TOKEN=something in worker/.dev.vars (never commit that file).
// If WRITE_TOKEN is not set, writing is turned off. Private by default.

const MAX_NOTE_LENGTH = 2000;
const MAX_FILE_BYTES = 10 * 1024 * 1024; // 10 MB
const FILE_KEY = /^[A-Za-z0-9._-]{1,128}$/;

export default {
  async fetch(request, env) {
    const cors = corsHeaders(request, env);

    if (request.method === "OPTIONS") {
      return new Response(null, { status: 204, headers: cors });
    }

    try {
      const res = await route(request, env);
      for (const [k, v] of Object.entries(cors)) res.headers.set(k, v);
      return res;
    } catch (err) {
      console.error(err);
      return json({ error: "Something went wrong on the server." }, 500, cors);
    }
  },
};

async function route(request, env) {
  const url = new URL(request.url);
  const path = url.pathname;
  const method = request.method;

  if (path === "/api/health" && method === "GET") {
    return json({ ok: true });
  }

  if (path === "/api/notes") {
    if (method === "GET") return listNotes(env);
    if (method === "POST") {
      if (!canWrite(request, env)) return unauthorized(env);
      return addNote(request, env);
    }
    return json({ error: "Method not allowed." }, 405);
  }

  if (path.startsWith("/api/files/")) {
    const key = decodeURIComponent(path.slice("/api/files/".length));
    if (!FILE_KEY.test(key)) {
      return json({ error: "File names may use letters, numbers, dot, dash and underscore (max 128)." }, 400);
    }
    if (method === "GET") return getFile(key, env);
    if (method === "PUT") {
      if (!canWrite(request, env)) return unauthorized(env);
      return putFile(key, request, env);
    }
    return json({ error: "Method not allowed." }, 405);
  }

  return json({ error: "Not found." }, 404);
}

// ---- Notes (D1) ----

async function listNotes(env) {
  const { results } = await env.DB.prepare(
    "SELECT id, body, created_at FROM notes ORDER BY id DESC LIMIT 50"
  ).all();
  return json({ notes: results });
}

async function addNote(request, env) {
  let data;
  try {
    data = await request.json();
  } catch {
    return json({ error: "Send JSON like {\"body\": \"hello\"}." }, 400);
  }
  const body = typeof data?.body === "string" ? data.body.trim() : "";
  if (!body) return json({ error: "\"body\" must be a non-empty string." }, 400);
  if (body.length > MAX_NOTE_LENGTH) {
    return json({ error: `"body" must be ${MAX_NOTE_LENGTH} characters or fewer.` }, 400);
  }

  const row = await env.DB.prepare(
    "INSERT INTO notes (body) VALUES (?) RETURNING id, body, created_at"
  ).bind(body).first();
  return json({ note: row }, 201);
}

// ---- Files (R2) ----

async function putFile(key, request, env) {
  const size = Number(request.headers.get("Content-Length") || 0);
  if (!size) return json({ error: "Send the file as the request body." }, 400);
  if (size > MAX_FILE_BYTES) return json({ error: "File is larger than 10 MB." }, 413);

  const contentType = request.headers.get("Content-Type") || "application/octet-stream";
  await env.FILES.put(key, request.body, { httpMetadata: { contentType } });
  return json({ stored: key }, 201);
}

async function getFile(key, env) {
  const object = await env.FILES.get(key);
  if (!object) return json({ error: "No file with that name." }, 404);
  const headers = new Headers();
  object.writeHttpMetadata(headers);
  headers.set("ETag", object.httpEtag);
  return new Response(object.body, { headers });
}

// ---- Helpers ----

function canWrite(request, env) {
  if (!env.WRITE_TOKEN) return false;
  const auth = request.headers.get("Authorization") || "";
  return auth === `Bearer ${env.WRITE_TOKEN}`;
}

function unauthorized(env) {
  const msg = env.WRITE_TOKEN
    ? "Missing or wrong password (Authorization: Bearer <WRITE_TOKEN>)."
    : "Writing is off. Set WRITE_TOKEN to turn it on (see README).";
  return json({ error: msg }, 401);
}

function corsHeaders(request, env) {
  const allowed = env.ALLOWED_ORIGIN || "*";
  const origin = request.headers.get("Origin") || "";
  return {
    "Access-Control-Allow-Origin": allowed === "*" ? "*" : (origin === allowed ? origin : allowed),
    "Access-Control-Allow-Methods": "GET, POST, PUT, OPTIONS",
    "Access-Control-Allow-Headers": "Content-Type, Authorization",
    "Access-Control-Max-Age": "86400",
    "Vary": "Origin",
  };
}

function json(data, status = 200, extraHeaders = {}) {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", ...extraHeaders },
  });
}
