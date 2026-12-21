# What this costs

Most of the stack is free until people use it a lot. Prices checked 2026-12-20 on each official page. Check again before you pay; they change.

| Service | Free | Paid | What it's for | Source |
|---|---|---|---|---|
| Cloudflare Workers | 100,000 requests/day | $5/month, includes 10M requests | Your API (the small server) | https://developers.cloudflare.com/workers/platform/pricing/ |
| Cloudflare D1 | 5 GB stored, 5M rows read/day, 100k rows written/day | Usage-based above that | Your database | https://developers.cloudflare.com/d1/platform/pricing/ |
| Cloudflare R2 | 10 GB-month stored; egress (downloads) always free | $0.015 per GB-month after | Files: images, uploads, exports | https://developers.cloudflare.com/r2/pricing/ |
| Cloudflare Pages | 500 builds/month | — | Your website | https://developers.cloudflare.com/pages/platform/limits/ |
| Firebase Realtime Database (Spark, optional) | 100 simultaneous connections, 1 GB stored, 10 GB/month downloaded | Pay-as-you-go plan | Live presence ("who's here now") | https://firebase.google.com/pricing |
| Stripe | No monthly fee | 2.9% + $0.30 per US card sale | Taking payments on the web | https://stripe.com/pricing |
| Apple Developer Program | — | $99/year | Publishing on the App Store | https://developer.apple.com/programs/ |
| App Store Small Business Program | — | Apple keeps 15% (under $1M/year) instead of 30% | Lower store fee; you must enroll | https://developer.apple.com/app-store/small-business-program/ |
| Google Play | — | $25 one time | Publishing on Google Play | https://support.google.com/googleplay/android-developer/answer/6112435 |
| Google Play service fee | — | 15% on your first $1M/year | Store fee on sales | https://support.google.com/googleplay/android-developer/answer/112622 |
| GitHub Actions (Free plan, private repos) | $12/month of included compute (about 2,000 Linux minutes) | Pay for extra | Automatic publishing | https://github.com/pricing |
| Claude (optional) | — | Pro $20/month billed monthly; Max $100/month; higher Max tier $200/month | AI help building it | https://claude.com/pricing |

A website plus API on Cloudflare's free plan costs $0/month. A domain name is extra and optional; `your-app.pages.dev` is free.

## Spend money only once you're already making it

Start free. Pay for a store account when the app is ready to ship, not before. Move to Workers Paid only when the free limits are close.

### Worksheet

Fill in your own numbers.

1. **Fixed costs per year** (A) = Apple $99 + Google $25 (first year only) + anything else you pay yearly or monthly × 12.
2. **Price** (P) = what someone pays once to unlock the app.
3. **What you keep per sale** (K):
   - App Store or Google Play: K = P × 0.85
   - Stripe, US card: K = P − (P × 0.029) − $0.30
4. **Unlocks needed per year** = A ÷ K, rounded up.
5. **Unlocks needed per month** = that ÷ 12, rounded up.

Taxes, refunds and currency changes are not in this worksheet.

### Worked example

> **These are example numbers, not a recommendation.**

- Fixed costs (A): Apple $99 + Google $25 + Claude Pro $20 × 12 = $240 → **$364/year**
- Price (P): **$4.99** one-time unlock
- Kept per store sale (K): $4.99 × 0.85 = **$4.24**
- Unlocks per year: $364 ÷ $4.24 = 85.8 → **86**
- Unlocks per month: 86 ÷ 12 = 7.2 → **8 a month to break even**

The same $4.99 sold on the web through Stripe keeps $4.99 − $0.14 − $0.30 = **$4.55**.

Drop Claude from the fixed costs and the store-only number is $124 ÷ $4.24 = 30 unlocks a year, about 3 a month.
