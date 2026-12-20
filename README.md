# stoatspace

> **AI-assisted project.** This codebase was created with [Claude](https://claude.com/claude-code)
> (Anthropic), directed and reviewed by a human author.

Stoatworks Labs as a 2007 scene kid's profile page: zebra print, glitter text, blinkies,
a Top 8 of projects, a profile song you have to press play on, and a stoat with a side
fringe. Live at **https://myspace.stoatworks-labs.com**. The real site, with 100% less
glitter, is [stoatworks-labs.com](https://stoatworks-labs.com).

It is three static files in `site/`: `index.html`, `style.css` and `app.js`. No build step,
no dependencies, no requests to anywhere else.

- The **profile songs** are made in the browser with Web Audio (a 1 kHz line-up tone at
  -18 dBFS at full volume, pink noise, a chiptune, two drifting clocks) and the Speech
  Synthesis API (a mic check). Nothing plays until the visitor presses play.
- **Comments, the view counter and calm mode** live in the visitor's own `localStorage`.
  Nobody else sees a comment, including me.
- **Calm mode** (bottom right) and `prefers-reduced-motion` stop every animation and the
  sparkle cursor.
- The **Top 8 pictures** are square crops of the project cards in
  `stoatworks-website/public/thumbs/`. The stoat is `mark-navy.png` from the same repo,
  with the fringe and bow drawn over it in SVG in `index.html`.

## Running it locally

```bash
python3 -m http.server 8765 --directory site
```

## Deploying

Every push to `main` deploys, through `.github/workflows/deploy.yml`: a smoke-check in
headless Chromium, `wrangler deploy`, then a check that the live page serves the new
`<head>`. It is a static-assets Worker on a zone route; the comment at the top of
`wrangler.toml` explains the DNS record the route depends on. The manual fallback, only
for when that workflow is broken:

```bash
cf-run npx --yes wrangler@4.116.0 deploy
```

## Keeping up with the real site

The project and board counts and the "Latest Blog Entries" box follow
[stoatworks-labs.com](https://stoatworks-labs.com/) on their own. Every hour
`.github/workflows/refresh.yml` runs `tools/refresh.py`, which reads the home page's
stats, `/catalog.json` and `/releases.xml` and rewrites only the marked parts of
`site/index.html`: the `data-auto` spans and the list under the `auto:blog` comment.
If the page changed, it commits to `main` and starts the deploy. Don't hand-edit those
parts, because the next run overwrites them. Everything else (the Top 8, comments,
blurbs and mood) stays hand-made.

```bash
python3 tools/refresh.py           # refresh locally
python3 tools/refresh.py --check   # exit 1 if the page is behind the real site
```

## Licence

MIT. Copy the layout, it's what we all did.
