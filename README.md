# Replicant Repair / declank.ai

Tucson AI help for small businesses: content cleanup, team training, automations and websites. This repository contains the approved design preview, including the Pueblo Revival repair shop, two-state replicant, persistent Tucson cactus neon with amber edge bulbs and project portfolio.

## Local preview

From the repository directory:

```sh
python3 -m http.server 4173 --bind 127.0.0.1 --directory public
```

Open http://127.0.0.1:4173.

## Structure

- `public/index.html`: page copy and accessible markup
- `public/styles.css`: responsive layout and visual design
- `public/app.js`: pixel scene, sign behavior, copy diagnostic and page interactions
- `public/assets/`: images, gameplay captures, the wordmark font and `share.png` (the link-preview image)
- `public/favicon.svg`: browser tab icon
- `public/robots.txt`: lets search engines and AI assistants crawl the site
- `public/pages.css`, `public/pages.js`: styles and the mobile menu for the inner pages
- Structured business data (schema.org JSON-LD) lives in the `<head>` of `public/index.html`; keep its prices in step with the page
- `vercel.json`: static deployment configuration, with `public` as the output directory
- The top menu is written in two places: `public/index.html` (homepage) and `HEADER` in `site-src/build.py` (every other page). Change both, then run the build.

There is no package installation or build step. Import this repository into Vercel using the Other preset. Git integration can deploy changes from the production branch and create previews for other branches.

## Inner pages, sitemap and AI files (generated)

The service pages (`/slop-check`, `/quick-repair` …), the answers (`/answers/...`), the FAQ, `sitemap.xml`, `llms.txt`, `llms-full.txt` and a `.md` copy of every inner page are generated from markdown in `site-src/`:

- `site-src/pages/*.md`: one file per page. The block between the `---` lines holds the title, description, prices for search engines and related links; the rest is the page.
- `site-src/llms-intro.md`: the top of `llms.txt`, including the price list.

After editing, run `python3 site-src/build.py` (needs the `markdown` and `pyyaml` Python packages) and commit the files it writes in `public/`. Don't edit the generated `.html` or `.md` files in `public/` directly; the next build overwrites them. The homepage is still hand-written.

Prices live in four places: the homepage, its structured data, `site-src/llms-intro.md` and the service pages in `site-src/pages/`. Change them together.

## Customer library (/library, password-protected)

`/library` lists every library title publicly; opening a file takes the customer password. The files are stored encrypted in `public/library-data/`, so this public repository never holds them in readable form, and the password isn't stored anywhere in it. Visitors' browsers decrypt the files after they enter the password, and the page remembers the unlock on that device until they press Lock.

- `library-src/`: the readable markdown, one file per entry (a folder becomes one entry, shown by its `README.md` and downloaded as a zip). It's git-ignored. On a fresh checkout, recreate it with `python3 site-src/library.py unpack`.
- After editing: run `python3 site-src/library.py`, then `python3 site-src/build.py`, and commit what they write in `public/` (`library.html`, `library.md`, `library-data/`).
- Both library commands ask for the password, or read it from `LIBRARY_PASSWORD`. Capital letters don't matter.
- To change the password: unpack with the old one, build with the new one, commit. Anyone unlocked will need the new password.
- Each library file starts with a header (`title`, `section`, `summary`, `time`, `works_with`, `updated`); the build reads it for the catalog.
- `public/library.js` and `public/library.css` run the page; `site-src/library.py` writes it. Needs the `cryptography` Python package as well as `markdown` and `pyyaml`.
- How safe it is: this keeps casual visitors and search engines out. Anyone with the password can pass files on, and a short password can be guessed by someone determined. Keep anything private out of the library.

## Preview status

The live intake form posts to FormSubmit for delivery to jason@declank.ai. The destination inbox must confirm FormSubmit’s activation email once. The email field sets the reply address. Search engines and AI assistants are allowed to crawl the site (`public/robots.txt`). Vercel still marks branch previews as noindex on its own. The custom domain is not connected by this project configuration.

## Asset notes

The repair shop and replicant are original concept artwork. Veyrakk gameplay and the portfolio projects belong to Jason Benson. Portfolio screenshots were captured from the supplied project URLs. The wordmark uses Phil Steinschneider's Blade Runner Movie Font recreation; its capital R is a complete movie-logo glyph, so the normal lowercase r letterform is intentionally used. Font source and terms: https://props.steinschneider.com/blade_runner/BRFont.htm . Body and display fonts are loaded from Google Fonts.

## Cactus animation

The sign uses a 78 × 236 pixel master with three aligned lighting states. The housing, pole and silhouette never move. Green tubes or selected amber bulbs briefly dim at random intervals. Reduced motion keeps the lights steady. The mobile sign is 124.8 pixels wide, 20% smaller than the 156 pixel concept, and sits behind the shop.

## Positioning

The page leads with AI slop as the hook, then widens to AI adoption across the business ("a personal trainer for your AI"). The slop section combines the "any business" message, the Real-or-Robot quiz and a "Six signs of slop" board (pick a sign, see the slop and the declanked version).

Hero scene: a man stands under a streetlight that flickers and sometimes stays off; when it's dark only his amber replicant eyes show. The Tucson cactus sign is fixed on the left side of the page throughout, showing through the section backgrounds.

Placeholders to confirm: the AI Game Plan price and the two-business-day reply time.
