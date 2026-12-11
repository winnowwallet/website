#!/usr/bin/env python3
"""Render the launch pages without replacing the maintained wallet guides."""
from pathlib import Path
from html import escape
import argparse
import copy
import hashlib
import json
import re
import runpy
import sys

PUBLIC = ('index', 'guides', 'updates', 'technical', 'architecture', 'vaults',
          'roadmap', 'privacy', 'lean-native', 'source', 'evidence', '404')
RENAMES = {'architecture.html': 'wallet-architecture.html',
           'vaults.html': 'protection.html', 'roadmap.html': 'whats-next.html',
           'privacy.html': 'privacy-guide.html'}
INCLUDES = {'phone': 'components/phone.fragment.html',
            'site-header': 'components/site-header.html',
            'site-footer': 'components/site-footer.html',
            'styles': 'styles.css', 'choreography': 'choreography.css',
            'art-direction': 'art-direction.css', 'hardware-3d': 'hardware-3d.js',
            'script': 'script.js', 'motion-loader': 'motion-loader.js',
            'quantum-lock': 'quantum-lock.js',
            'dot-field': 'dot-field.js', 'studio-light-css': 'studio-light.css',
            'studio-light-js': 'studio-light.js',
            'engineering-universe': 'engineering-universe.js',
            'accent-palettes-css': 'accent-palettes.css',
            'accent-palettes-js': 'accent-palettes.js', 'device': 'device.js',
            'native-screens': 'native-screens.js',
            'native-screens-css': 'native-screens.css', 'pages': 'pages.css',
            'guides-css': 'guides.css', 'editorial': 'editorial.css',
            'site-shell': 'site-shell.css', 'pages-js': 'pages.js',
            'checked': 'checked.css', 'reading': 'reading.css',
            'architecture-skin': 'architecture-skin.css', 'recording-css': 'recording.css'}

def native_screens(root, manifest=None):
    """Use the already verified journey media at build time; retain each missing fallback.

    build-site validates every file against journey-provenance.json before calling
    this function. No browser fetch, new downloader, workflow or app dependency.
    Require a complete light/dark pair from the same run for each slot. Legacy
    single-appearance or incomplete media retains that slot's reviewed local pair.
    """
    sources = json.loads((root / 'site/native-screen-map.json').read_text())
    sources = copy.deepcopy(sources)
    if manifest is not None:
        if (manifest.get('version') != 2 or manifest.get('result') != 'passed'
                or manifest.get('branch') != 'main'
                or not re.fullmatch(r'https://github.com/winnowwallet/winnow-lean/actions/runs/\d+(/attempts/\d+)?', manifest.get('run_url', ''))):
            raise ValueError('launch images require verified official main journey media')
        shots = {shot['name']: shot for shot in manifest['screenshots']}
        for key, source in sources.items():
            selection = source['ciCapture']
            names = {style: selection['name'] + '-' + style for style in ('dark', 'light')}
            pair = {style: shots.get(name) for style, name in names.items()}
            if any(shot is None or shot.get('test') != selection['test']
                   or (shot['width'], shot['height']) != (1206, 2622) for shot in pair.values()):
                print(f'launch images: {key}: no matching appearance pair; retaining local images', file=sys.stderr)
                continue
            source['nativeCapture'] = {
                style: f"screenshots/{names[style]}.png?v={shot['sha256'][:16]}"
                for style, shot in pair.items()}
            source['title'] = selection['title']
            print(f"launch images: {key}: {selection['name']} ({manifest['source_sha'][:12]})", file=sys.stderr)
    for source in sources.values():
        source.pop('ciCapture')
    revision = ('ci-' + manifest['source_sha'] if manifest else
                'bundled-' + hashlib.sha256(json.dumps(sources, sort_keys=True).encode()).hexdigest()[:16])
    script = (root / 'site/src/native-screens.js').read_text()
    return script.replace('/*NATIVE-SOURCE-DATA*/', json.dumps(sources).replace('<', '\\u003c')).replace(
        '/*NATIVE-SOURCE-REVISION*/', json.dumps(revision))


def launch_evidence(root, manifest=None):
    """Present the recorded run without changing its facts or verification path."""
    checked = runpy.run_path(str(root / 'scripts/build-site'))['checked_section']
    run = manifest or json.loads((root / 'docs/assets/journey-provenance.json').read_text())
    evidence = checked(run).replace(
        'The screens above come from the newest run that passed.',
        'This record identifies the tested source, device and individual journeys.')
    if manifest is None:
        evidence = evidence.replace('CHECKED ON EVERY COMMIT', 'RECORDED APP TESTS')
        evidence = evidence.replace('Every change runs the app.', 'Tests you can inspect.')
        evidence = evidence.replace('Each change to Winnow builds the app from its Lean source, runs it in a simulator against a private Bitcoin node, and records what happened.',
            'This archived run built Winnow from its Lean source and recorded its journeys on a private Bitcoin node. See the date below and follow the CI run for its full results.')
    heading = re.search(r'<div class="section-heading">.*?</div>', evidence, re.S).group()
    evidence = evidence.replace(heading, '', 1).replace(
        '<div class="checked-copy">', '<div class="checked-copy">' + heading, 1)
    passed = sum(test['result'] == 'passed' for test in run['tests'])
    recorded = escape(str(run.get('normalized_at') or '')[:10])
    run_link = (f'<a class="run-open" href="{escape(run["run_url"], quote=True)}">Open the CI record <span aria-hidden="true">↗</span></a>'
                if run.get('run_url') else '')
    summary = f'''<div class="checked-results"><div class="run-overview">
<div class="run-overview-top"><span>THE RECORDED RUN</span><span>{recorded}</span></div>
<div class="run-numbers"><div><strong>{passed}<span> / {len(run['tests'])}</span></strong><span>journeys passed</span></div><div><strong>{len(run['screenshots'])}</strong><span>recorded screens</span></div></div>
{run_link}</div><h3 class="results-heading">Inside this run <span>Journey / result</span></h3>'''
    evidence = evidence.replace('<ol class="test-list"', summary + '<ol class="test-list"', 1)
    evidence = evidence.replace('</ol></div>', '</ol></div></div>', 1)
    evidence = evidence.replace('<ul class="gates">', '<details class="run-checks"><summary>Checks behind this run</summary><ul class="gates">', 1)
    evidence = evidence.replace('it does not test again.</p>', 'it does not test again.</p></details>', 1)
    return evidence



def site_icons(html, prefix=''):
    """Use one brand mark across launch, imported and generated pages."""
    html = re.sub(r"""<link\b[^>]*\brel=["'](?:icon|shortcut icon|apple-touch-icon)["'][^>]*>""", '', html, flags=re.I)
    icons = (f'<link rel="icon" type="image/png" sizes="32x32" href="{prefix}assets/favicon-32.png?v=winnow-20261210">'
             f'<link rel="icon" type="image/svg+xml" href="{prefix}assets/favicon.svg?v=winnow-20261210">'
             f'<link rel="apple-touch-icon" href="{prefix}assets/apple-touch-icon.png?v=winnow-20261210">')
    return html.replace('</head>', icons + '</head>')


def local_review_links(html):
    """Only the explicit local review build links to locally served reskins."""
    return (html.replace('https://census.winnowwallet.com/', 'http://127.0.0.1:8922/')
                .replace('https://compare.winnowwallet.com/', 'http://127.0.0.1:8923/'))


def launch_recording(manifest=None):
    """Use verified build media when present; otherwise play the published recording."""
    if manifest is not None:
        names = [shot['name'] for shot in manifest['screenshots']]
        poster = next((name for name in ('07-home-after-send', '07-home-after-send-dark') if name in names), names[0])
        video = 'videos/wallet-journey.mp4'
        poster = f'screenshots/{poster}.png'
        source = 'recording.html'
        note = 'Private ' + str(manifest.get('network') or 'regtest') + ' · recorded by CI'
    else:
        video = 'https://winnowwallet.com/videos/wallet-journey.mp4'
        poster = 'https://winnowwallet.com/screenshots/07-home-after-send.png'
        source = 'https://winnowwallet.com/recording'
        note = 'Published by Winnow · recorded in the app'
    return f'''<dialog class="recording-dialog" id="journey-dialog" aria-labelledby="video-title" aria-describedby="video-description">
<form method="dialog" class="recording-close"><button autofocus aria-label="Close recording"><span aria-hidden="true">×</span></button></form>
<div class="recording-layout"><div class="recording-copy"><p class="recording-kicker">WATCH IT WORK</p><h2 id="video-title">The wallet, <br>in action.</h2><p id="video-description">See real wallet journeys, recorded in the app.</p><p class="recording-source">{escape(note)}<br><a href="{source}">Recording &amp; source <span aria-hidden="true">↗</span></a></p></div>
<video controls playsinline preload="none" poster="{poster}" aria-label="Winnow wallet journey recording"><source src="{video}" type="video/mp4"><a href="{source}">Watch the wallet recording</a>.</video></div></dialog>'''


def render(root, manifest=None):
    src = root / 'site/src'
    pages = {}
    screens = native_screens(root, manifest)
    evidence = launch_evidence(root, manifest)
    blog = runpy.run_path(str(root / 'scripts/blog-content.py'))
    posts = blog['published_posts'](root)
    paths = ([src / (name + '.html') for name in PUBLIC]
             + [src / 'blog/index.html']
             + sorted((src / 'research').rglob('*.html')))
    inputs = [(path.relative_to(src), path.read_text(), None) for path in paths]
    inputs.extend((Path(post['name']), post['template'], post) for post in posts)
    for relative, text, post in inputs:
        text = text.replace('<!--CHECKED-SECTION-->', evidence)
        text = text.replace('<!--BLOG-POSTS-->', blog['listing'](posts))
        text = text.replace('<!--RECORDING-DIALOG-->', launch_recording(manifest))
        text = text.replace('<!--RECORDING-URL-->', 'recording.html' if manifest else 'https://winnowwallet.com/recording')
        text = site_icons(text)
        for name, source in INCLUDES.items():
            included = screens if name == 'native-screens' else (src / source).read_text()
            text = text.replace('<!--INCLUDE:' + name + '-->', included)
            text = text.replace('/*INCLUDE:' + name + '*/', included)
        mobile_style = '<style data-blog-shell>' if post else '<style>'
        text = text.replace('</head>', mobile_style + (src/'mobile.css').read_text() + '</style></head>')
        text = re.sub(r'<!--REVIEW-ONLY:START-->.*?<!--REVIEW-ONLY:END-->', '', text, flags=re.S)
        text = text.replace('<!--MOTION-CONTROL-->', '<button id="site-motion-toggle" aria-pressed="false">Pause motion</button>' if relative == Path('index.html') else '')
        text = re.sub(r'<meta name="robots" content="noindex,nofollow">', '', text)
        if relative.name == 'roadmap.html':
            text = re.sub(r'<nav class="roadmap-options".*?</nav><p class="option-description">.*?</p>', '', text, flags=re.S)
        # Original guide and policy URLs stay intact. Our introductory pages have
        # distinct names; absolute links to the maintained guides are unchanged.
        for old, new in RENAMES.items():
            text = text.replace('href="' + old, 'href="' + new)
        if len(relative.parts) > 1:
            prefix = '../' * (len(relative.parts) - 1)
            text = re.sub(r'\b(href|src)="(?!https?:|data:|mailto:|#|/)([^"]+)"', lambda m: m[1]+'="'+prefix+m[2]+'"', text)
            text = text.replace("url('assets/", "url('"+prefix+"assets/").replace('url(assets/', 'url('+prefix+'assets/')
        assert 'INCLUDE:' not in text, relative
        if post:
            # Article content and authored asset URLs are already relative to
            # their published location, so do not rebase or rewrite them.
            text = text.replace(blog['HEAD_SLOT'], post['head'])
            text = text.replace(blog['MAIN_SLOT'], post['main'])
        pages[RENAMES.get(str(relative), str(relative))] = text
    # Both architecture entry points retain the complete founder-authored page.
    pages['architecture.html'] = pages['wallet-architecture.html']
    pages['blog/feed.xml'] = blog['feed'](posts)
    sitemap = blog['sitemap'](root, posts)
    if sitemap is not None:
        pages['sitemap.xml'] = sitemap
    return pages


def shared_shell(root, html, name):
    """Keep maintained guides and generated journey pages on the same navigation."""
    prefix = '../' * (len(Path(name).parts) - 1)
    html = site_icons(html, prefix)
    if not re.search(r'<header\b', html):
        return html
    html = re.sub(r'<style data-shared-shell>.*?</style>', '', html, flags=re.S)
    src = root / 'site/src'
    header = (src / 'components/site-header.html').read_text().strip()
    footer = (src / 'components/site-footer.html').read_text().replace('<!--MOTION-CONTROL-->', '').strip()
    for old, new in RENAMES.items():
        header = header.replace('href="' + old, 'href="' + new)
        footer = footer.replace('href="' + old, 'href="' + new)
    prefix = '../' * (len(Path(name).parts) - 1)
    def paths(text):
        return re.sub(r'\b(href|src)="(?!https?:|data:|mailto:|#|/)([^"]+)"',
                      lambda m: m[1] + '="' + prefix + m[2] + '"', text)
    html = re.sub(r'<header\b[^>]*>.*?</header>', paths(header), html, count=1, flags=re.S)
    html = re.sub(r'<footer\b[^>]*>.*?</footer>', paths(footer), html, count=1, flags=re.S)
    html = re.sub(r'<body(\s[^>]*)?>', lambda m: m[0] if re.search(r'class="[^"]*\bsubpage\b', m[0]) else '<body class="subpage">' if not m[1]
                  else ('<body' + re.sub(r'class="', 'class="subpage ', m[1], count=1) + '>'
                        if 'class="' in m[1] else '<body class="subpage"' + m[1] + '>'), html, count=1)
    fonts = "@font-face{font-family:Degular;src:url('" + prefix + "assets/fonts/Degular-Regular.woff2');font-weight:400;font-display:swap}"
    return html.replace('</head>', '<style data-shared-shell>' + fonts + (src / 'site-shell.css').read_text() + '</style></head>')

def build(root, check=False):
    for name, text in render(root).items():
        output = root / 'docs' / name
        if check:
            if not output.exists() or output.read_text() != text:
                raise SystemExit(f'{name} is stale; run scripts/build-site')
        else:
            output.parent.mkdir(parents=True, exist_ok=True)
            output.write_text(text)

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument('--check', action='store_true')
    args = parser.parse_args()
    build(args.root, args.check)
