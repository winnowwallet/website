# Launch website source

The launch pages live in `site/src`; `scripts/build-site` bakes them into `docs`.
Run `python3 -m unittest discover -s scripts/tests`, `scripts/build-site`, and
`scripts/check-site --allow-missing-private-fonts` in a public checkout. Use the
strict `scripts/check-site` when licensed fonts are installed, as deployment does.
Git LFS must be hydrated for the existing journey media.

The maintained guides, privacy policy, release-note pointers, research, security
records and blog source files remain at their existing URLs. The shorter launch
explainers use `protection.html`, `wallet-architecture.html`, `privacy-guide.html`
and `whats-next.html`. The prior generated homepage is available at `journeys.html`;
the original CI media refresh and recording page still run through `build-site`.

Blog article content matches website main f21ef342f1d4299201a12afa03c9506f84a86b0e,
including the December 6 quantum-safe locks article.

## Publishing blog articles

Keep authoring published articles in `docs/blog/<slug>/index.html`, as before.
To add one, copy an existing article into a new slug directory, then update its
content, title, description, canonical URL, and `article:published_time` metadata.
Use `article:modified_time` only when an update date should appear. Keep the
article inside its existing `<main>` element; its text, markup, and relative
links are preserved. Keep drafts in `drafts/` until they are ready to publish.

Run `scripts/build-site` and `scripts/check-site`, review the article and blog
listing, then include the generated changes in the normal commit/PR workflow.
The build discovers all published articles, sorts them newest first, and updates
the listing, RSS feed, and blog sitemap entries automatically. Removing a
published article directory removes its entries on the next build. Invalid or
missing article metadata stops the build rather than publishing an incomplete
entry. `scripts/build-site --check` detects stale generated output in CI.

The listing layout remains in `site/src/blog/index.html`; shared styling remains
in `site/src/editorial.css`. Do not edit generated listing cards or feed entries
by hand. The RSS feed contains titles, dates, summaries and links for subscribers;
it is generated from the article files, not fetched to recreate them. There is no
RSS polling, new publishing service, or change to the existing deployment schedule.

## Native wallet media

Homepage screen selection is in `site/native-screen-map.json`. `build-site` passes
its validated journey manifest to the launch renderer, which selects each named
capture from its expected test. The existing `fetch-journey-media` and six-hour
workflow schedule supply official main's latest successful recording. Visitors
load local static image files; there is no browser GitHub API call.

Native images under `docs/assets/native` remain fallbacks when there is no CI
manifest, a selected capture is absent, its test differs, or its dimensions do not
fit the phone frame. The bundled pairs are lossless WebP copies of native regtest
captures from app PR #151. Its capture source tree matches the squash-merged tree.
`site/native-screen-provenance.json` records the run, artifact, source and merge
commits, plus the original PNG and bundled WebP hashes. These test captures are
not live-wallet transaction evidence. The production importer still accepts only
successful official main runs; this reviewed bundle does not relax that gate. A slot uses CI only when both `-light` and `-dark` variants are valid
in the same run. Older single-appearance media keeps the local pair. Capture
hashes version image URLs; the website never recolors an app screenshot.
Check screen selection, framing and app-release alignment before publishing;
a successful test does not establish marketing-image quality.
Only `docs` is deployed. Source assets are committed under `docs/assets`;
no package installation is required for the Python build.
