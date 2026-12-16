# Launch website source

The launch pages live in `site/src`; `scripts/build-site` bakes them into `docs`.
Run `python3 -m unittest discover -s scripts/tests`, `scripts/build-site`, and
`scripts/check-site --allow-missing-private-fonts` in a public checkout. Use the
strict `scripts/check-site` when licensed fonts are installed, as deployment does.
Run `scripts/fetch-journey-media` first; see the main README.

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

`site/native-screen-map.json` names the capture and test for each of the homepage's
eight screens. `build-site` takes them from the fetched journey media, a plain name for
light (`02-home-funded`) and `-dark` for dark. A screen with no dark capture shows its
light one in both themes; a missing screen stops the build. Images are never recolored.
Check screen selection, framing and app-release alignment before publishing;
a successful test does not establish marketing-image quality.
Only `docs` is deployed. Source assets are committed under `docs/assets`;
no package installation is required for the Python build.
