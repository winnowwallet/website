# Winnow website

The website, public documentation, and blog for https://winnowwallet.com.
The wallet app lives in [winnowwallet/winnow-lean](https://github.com/winnowwallet/winnow-lean),
its Lean 4 rewrite. The earlier Swift app is in
[winnowwallet/winnow](https://github.com/winnowwallet/winnow); its recordings and
screenshots are committed here as reference media, shown only when a build cannot
fetch the Lean app's CI media (see below).

## Work on the site

Python 3.11+ and Git LFS are required. No Xcode or wallet build is needed.

```sh
git lfs install --local
git lfs pull
scripts/build-site
scripts/check-site --allow-missing-private-fonts
python3 -m unittest discover -s scripts/tests
python3 -m http.server --directory docs 8765
```

`docs/` is the public root. `scripts/build-site` generates the launch pages from
`site/src`, plus the journey gallery and recording page. Continue editing published
blog articles directly in `docs/blog/<slug>/index.html`. The build discovers those
articles and updates the existing blog listing, `/blog/feed.xml`, and sitemap.
It refreshes the shared page shell while preserving each article's main content.
RSS is an output for subscribers, not an input that rebuilds the articles.
Maintained wallet guides also remain directly editable in `docs/`; see
[site/README.md](site/README.md) for the page map and publishing steps. Markdown
drafts live in `drafts/`, outside the deployment tree. Do not publish a draft until
it is ready.

`migration.json` records the original personal-blog URLs and article dates.
Article text, dates, and authorship are preserved; the personal blog's old
Winnow posts forward to these routes.

## Evidence and offline guides

`upstream/source.json` pins the wallet revision supplying `upstream/UITests/`.
The site checks screenshots against that read-only snapshot without running app
tests or claiming new test results. Recordings retain their original provenance.
Website source was extracted from wallet commit 7751cfd30f5e1b108fcfe322db38b76948a0bb1d.

CI builds take the wallet's newest UI-journey media instead, when they can.
`scripts/fetch-journey-media` downloads the `journey-media` artifact of the
newest successful `ci.yml` run on the wallet's main, checks every file against
its `journey-provenance.json` (version 2: run, commit, device, each test's
result), and writes the screenshots, `videos/wallet-journey.mp4` and the
manifest over the committed media in the CI workspace only; never commit them.
`scripts/build-site` then builds `journeys.html` (including its hero and gallery)
and the recording page from the manifest, captioned by the `screenshots` entries
in `docs/journeys.json`. The launch homepage selects eight captures using
`site/native-screen-map.json` and the same validated manifest. Missing captures
retain the bundled native regtest captures under `docs/assets/native`; their
source and file hashes are recorded in `site/native-screen-provenance.json`. Each slot requires
both `-light` and `-dark` captures from its expected test in the same run; an
incomplete pair retains both local variants. Images are never recolored. When
the fetch fails it says why and the committed reference media are published.
The wallet repository is public and sends nothing here: the site workflow runs
every six hours (and on push), lists the wallet's runs without a token, and
downloads the artifact with its own `GITHUB_TOKEN`, since GitHub serves artifact
zips only to authenticated requests. A scheduled build deploys only when the
fetched manifest's commit differs from the one winnowwallet.com shows.

The wallet retains offline guide snapshots. A website deploy does not change a
released app; copy reviewed guide changes into the app separately.

## Deployment

Pull requests validate the website; nothing is uploaded. Main deploys only
`docs/` to the existing Cloudflare Pages project `winnow`: the deploy job checks
out the commit, takes the journey media and builds the site itself, rather than
receiving it as an artifact, so the private repository's artifact storage quota
cannot stop a deploy. The `website`
environment requires `CF_API_TOKEN` and `CF_ACCOUNT_ID`. Set its deployment
branch policy to main. Validation receives no deployment secrets.

Licensed Degular Regular and Medium webfonts are kept in the private
`winnowwallet/website-private` repository under `fonts/`. In the `website`
environment, set `WEBSITE_PRIVATE_SHA` to its full commit SHA and
`WEBSITE_PRIVATE_TOKEN` to a token with read-only Contents access to that
repository only. Deployment verifies both font hashes and copies only the two
WOFF2 files into `docs/assets/fonts/`; missing or changed files stop deployment.
Keep receipts and license records out of the public site. The deployed webfonts
are downloaded by browsers, so private source storage is not access control.

Public checkouts and PR checks need no private access and use system-font
fallbacks. Their explicit `--allow-missing-private-fonts` check permits only the
two licensed font preloads to be absent. Deployment uses the strict check after
verifying and copying both files. For a licensed local preview, place the same two files in the ignored
`docs/assets/fonts/` directory. Do not commit fonts or convert demo files.

## Launch pages

See [site/README.md](site/README.md) for the launch-page source and guide URL map.
