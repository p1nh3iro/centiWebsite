# Centi website

The public site of the Centi app (Pinus Software): a landing page, the privacy policy and the account-deletion page that Google Play requires (Centi #41, #42).
Plain static HTML and one stylesheet: no build step, no framework, no cookies, no analytics, no scripts, no third-party content (system font stack), so the policy's "this website" statement stays true.

| Path (in `public/`) | Page |
|---|---|
| `/`, `/en/` | Landing, Portuguese and English |
| `/privacidade/` | Privacy policy, Portuguese (the reference version) |
| `/en/privacy/` | Privacy policy, English translation |
| `/eliminar-conta/`, `/en/delete-account/` | Account deletion |
| `/termos/`, `/en/terms/` | Terms of use (prices, shops, shared lists) |
| `/join/` | Shared list invite page; `/.well-known/assetlinks.json` lets the app open it |
| `/privacy`, `/delete-account` | Redirect to the English pages (`_redirects`) |

Everything served lives in **`public/`**; the rest of the repository is not published.

Hosting: Cloudflare Pages, free plan, project `centibypinus`, **https://centibypinus.pages.dev**. Connected to this GitHub repository: every push to `main` publishes (no GitHub Actions); other branches get preview addresses. Build settings: framework preset None, no build command, output directory `public`. `_headers` sets a strict CSP (only this site's own files); `404.html` keeps unknown paths from serving the home page.

When the app changes what data it handles, update both policies, their "last updated" date and `docs/data-safety.md` in the Centi repository in the same change.

Checks: `python3 tools/check.py` (files exist, no external requests, links resolve, languages, redirects, headers).
Tests for the checker: `python3 -m unittest tools/test_check.py` (markup rules on small HTML strings).
Preview locally: `python3 -m http.server 8000` in `public/`, then http://localhost:8000 (`_redirects` and `_headers` only apply on Cloudflare).
