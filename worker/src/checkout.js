// OPTIONAL: take payments on the web with Stripe Checkout.
// Not wired in by default. Nothing here runs until you add it to index.js.
//
// 1. In Stripe (Test mode on), create a Product with a Price. Copy the price ID (price_...).
// 2. Save your Stripe secret key as a Worker secret (never in a file):
//      npx wrangler secret put STRIPE_SECRET_KEY
//    For local testing, add STRIPE_SECRET_KEY=sk_test_... to worker/.dev.vars.
// 3. In index.js, add:
//      import { handleCheckout } from "./checkout.js";
//    and inside route():
//      if (path === "/api/checkout" && method === "POST") return handleCheckout(request, env);
// 4. Your site sends POST /api/checkout and goes to the returned `url`.
//
// Use test keys (sk_test_...) until you have tried the full flow on a real phone.

const PRICE_ID = /^price_[A-Za-z0-9]+$/;

export async function handleCheckout(request, env) {
  if (!env.STRIPE_SECRET_KEY) {
    return Response.json({ error: "Payments are not set up (no STRIPE_SECRET_KEY)." }, { status: 501 });
  }

  let data;
  try {
    data = await request.json();
  } catch {
    return Response.json({ error: "Send JSON like {\"priceId\": \"price_123\"}." }, { status: 400 });
  }

  const priceId = String(data?.priceId || "");
  if (!PRICE_ID.test(priceId)) {
    return Response.json({ error: "\"priceId\" should look like price_123." }, { status: 400 });
  }

  // Where Stripe sends people afterwards. Change to your real site.
  const site = env.ALLOWED_ORIGIN && env.ALLOWED_ORIGIN !== "*" ? env.ALLOWED_ORIGIN : new URL(request.url).origin;

  const form = new URLSearchParams({
    mode: "payment",
    "line_items[0][price]": priceId,
    "line_items[0][quantity]": "1",
    success_url: `${site}/?paid=1`,
    cancel_url: `${site}/?paid=0`,
  });

  const res = await fetch("https://api.stripe.com/v1/checkout/sessions", {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.STRIPE_SECRET_KEY}`,
      "Content-Type": "application/x-www-form-urlencoded",
    },
    body: form,
  });

  const session = await res.json();
  if (!res.ok) {
    console.error("Stripe error", session?.error?.message);
    return Response.json({ error: "Could not start checkout." }, { status: 502 });
  }
  return Response.json({ url: session.url });
}
