# Store lessons

Things that bite, learned the hard way. Stores change their rules; when this page and the store disagree, the store wins. Last checked December 2026.

## Google Play

- **A commit can cancel a review that's under way.** Play's default is to cancel what's in review and resubmit. The tools ask Play not to (`ERROR_IF_IN_REVIEW`), and that flag has still failed to protect a review. So before any `--commit`, open Play Console → your app → **Publishing overview** and **Submission activity**. If anything says **In review**, don't commit. The tools refuse to commit until you pass `--nothing-in-review`, which means "I looked just now."
- **There's no API for review status.** `play_status.py` shows tracks and listings, not what's in review. Only Play Console shows that.
- **One release, one edit.** Every commit can cancel what's already in review, including your own last commit. When a release changes the bundle and the listing or screenshots, send them together with `play_ship.py`: it's the safest way to avoid cancelling your own review. Two tracks (say production and closed testing) go together with `play_release.py --track production,alpha`.
- **Managed publishing** is set per app in Publishing overview. With it on, an approved change waits until you press **Publish**. With it off, an approved change goes live on its own. Know which you have.
- **"Changes cannot be sent for review automatically."** After a rejection, or when Play Console already holds unsent changes, a normal commit fails. Commit with `--commit --not-sent-for-review`, then press **Send changes for review** in Publishing overview.
- **Limits:** title 30, short description 80, full description 4000, release notes 500 per language. Phone screenshots: 2 to 8, each side 320 to 3840 px, long side at most twice the short side. Feature graphic 1024x500. Icon 512x512.
- **Policy words.** No prices, promotions, "best", "#1", "top" or rankings in the title, short description, screenshots or promo text. "Free" in a description is usually fine; in the title or screenshot text it often gets rejected. No emoji or ALL CAPS in the title unless that's how your brand is written.
- **A new listing language** gets no images of its own. Play shows the default language's screenshots until you add some.

## App Store Connect

- **Locked while in review.** A version waiting for review or in review takes no text or screenshot changes. Promotional text is the exception: it can change any time. Name and subtitle stay locked while any submission on any platform holds the app info.
- **Where text lives.** Name, subtitle and privacy URL belong to the app info. Description, keywords, promotional text, What's New, support URL and marketing URL belong to the version. `asc_text.py` sends each to the right place.
- **A new version copies** description, keywords, URLs, screenshots and review info, but not promotional text. `ios_release.py create` copies it over.
- **Names are unique per locale, and a name change is instant.** A name taken in one locale may be free in another. An accepted name change takes effect at once. `asc_text.py` needs `--allow-name` to send one.
- **Keywords:** 100 characters, comma-separated, no spaces after commas (spaces count). Apple combines words across the name, subtitle and keywords, so a word already in the name or subtitle is wasted in keywords. Don't repeat words, and skip "app". `preflight.py` checks all of this.
- **Screenshots:** iPhone 6.9" (`APP_IPHONE_67`, 1320x2868 or 1290x2796) is the one iPhone size Apple requires. An old 6.5" set keeps showing on 6.5" phones, so remove it when you upload a new 6.9" set (`asc_shots.py --remove APP_IPHONE_65`). iPad 13" is `APP_IPAD_PRO_3GEN_129` (2064x2752). Up to 10 per set, RGB with no transparency. Uploads take a few minutes to process.
- **Previews must be full-screen captures of the app.** A framed preview (the app inside a border or device) has been rejected. `compose.py` scales each clip to fill the frame and refuses takes that would lose much of the screen. App Previews run 15 to 30 seconds.
- **Release type.** `MANUAL` means you press **Release this version** after approval. `AFTER_APPROVAL` releases on its own. `ios_release.py create` copies the type from the version on sale.
- **Website-only steps.** A first in-app purchase must be added to the version's submission on the website. App Privacy answers have no API either.
- **In-app purchases.** An approved IAP description can't be edited in place; sending a new one starts an edit, and the approved text stays live until the edit is approved. A submit that always fails with "try again later" can mean the IAP has no App Review screenshot.
- **Export compliance** is a legal answer about encryption. The tools never answer it for you; pass `--no-nonexempt-encryption` only if it's true for your app.

## Both stores

- **Real screens only.** Screenshots and previews show what the app really does. Seeded demo data is fine. No mock-ups of features that don't exist.
- **No other companies' names or trademarks** in names, subtitles, keywords, captions or descriptions. Use plain words for what the app does.
- **Every frame in a language's set is in that language,** including dates, units and buttons.
- **Sibling apps need their own look.** Several apps from one developer with the same screenshot template have drawn a spam rejection (App Review 4.3).
- **Store text is yours.** It's your voice and your promise to the people who download the app. Check every word before it goes out, including words an agent helped with.
- **Read back after every send.** A tool saying "sent" isn't the same as the store showing it.
