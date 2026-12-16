"""The homepage selects real, verified CI captures without fabricating variants."""
import copy
import json
from pathlib import Path
import runpy
import unittest

ROOT = Path(__file__).resolve().parents[2]
launch = runpy.run_path(str(ROOT / 'scripts/build-launch.py'))
MAPPING = json.loads((ROOT / 'site/native-screen-map.json').read_text())


def sources(script):
    return json.loads(script.split('const sources = ', 1)[1].split(';', 1)[0])


class LaunchMediaTests(unittest.TestCase):
    def manifest(self):
        return {'version': 2, 'branch': 'main', 'result': 'passed',
                'source_sha': 'a' * 40,
                'run_url': 'https://github.com/winnowwallet/winnow-lean/actions/runs/42',
                'screenshots': [dict(name=s['name'] + style, test=s['test'],
                                     width=1206, height=2622, sha256=digest * 64)
                                for s in MAPPING.values() for style, digest in (('', 'a'), ('-dark', 'b'))]}

    def test_each_screen_shows_its_own_light_and_dark_capture(self):
        rendered = sources(launch['native_screens'](ROOT, self.manifest()))
        self.assertEqual(len(rendered), 8)
        for key, source in rendered.items():
            name = MAPPING[key]['name']
            self.assertEqual(source['nativeCapture'], {
                'light': f'screenshots/{name}.png?v=' + 'a' * 16,
                'dark': f'screenshots/{name}-dark.png?v=' + 'b' * 16})

    def test_a_screen_without_a_dark_capture_shows_its_light_one(self):
        manifest = self.manifest()
        name = MAPPING['trustee']['name']
        manifest['screenshots'] = [s for s in manifest['screenshots'] if s['name'] != name + '-dark']
        capture = sources(launch['native_screens'](ROOT, manifest))['trustee']['nativeCapture']
        self.assertEqual(capture['dark'], capture['light'])
        self.assertIn(name + '.png', capture['light'])

    def test_a_missing_or_unusable_screen_stops_the_build(self):
        for change in ({'name': 'renamed'}, {'test': 'testUnrelated'}, {'width': 640, 'height': 640}):
            for index in (0, 1):
                if index and 'name' in change:
                    continue  # no dark capture: the light one is shown
                manifest = self.manifest()
                manifest['screenshots'][index].update(change)
                with self.subTest(change=change, index=index), self.assertRaisesRegex(ValueError, 'homepage screen home'):
                    launch['native_screens'](ROOT, manifest)

    def test_fork_failed_run_or_non_main_cannot_supply_homepage_images(self):
        for change in ({'branch': 'proposal'}, {'result': 'failed'},
                       {'run_url': 'https://github.com/elsewhere/app/actions/runs/42'}):
            manifest = self.manifest()
            manifest.update(change)
            with self.assertRaises(ValueError):
                launch['native_screens'](ROOT, manifest)


def recorded_run():
    """A real run's manifest."""
    return json.loads((ROOT / 'scripts/tests/fixtures/journey-provenance.json').read_text())


class LaunchEvidenceTests(unittest.TestCase):
    def test_without_media_there_is_no_homepage(self):
        pages = launch['render'](ROOT)
        self.assertNotIn('index.html', pages)
        self.assertIn('guides.html', pages)

    def test_supplied_run_drives_evidence_and_escapes_displayed_metadata(self):
        manifest = recorded_run()
        manifest['device']['name'] = '<script>device</script>'
        manifest['normalized_at'] = '2026-12-08T12:00:00+00:00'
        html = launch['launch_evidence'](ROOT, manifest)
        self.assertIn('2026-12-08', html)
        self.assertIn('&lt;script&gt;device&lt;/script&gt;', html)
        self.assertNotIn('<script>device</script>', html)
        self.assertIn(manifest['run_url'], html)
        for test in manifest['tests']:
            self.assertIn(test['name'], html)

    def test_summary_counts_follow_the_supplied_record(self):
        manifest = recorded_run()
        manifest['tests'] = manifest['tests'][:2]
        manifest['screenshots'] = manifest['screenshots'][:3]
        html = launch['launch_evidence'](ROOT, manifest)
        self.assertIn('<strong>2<span> / 2</span></strong>', html)
        self.assertIn('<strong>3</strong><span>recorded screens</span>', html)


class SharedShellTests(unittest.TestCase):
    def test_nested_page_uses_shared_icons_and_preserves_other_head_links(self):
        page = '<html><head><link rel="icon" href="data:old"><link rel="apple-touch-icon" href="old.png"><link rel="canonical" href="https://winnowwallet.com/research/"></head><body></body></html>'
        html = launch['shared_shell'](ROOT, page, 'research/index.html')
        self.assertNotIn('data:old', html)
        self.assertEqual(html.count('rel="icon"'), 2)
        self.assertIn('../assets/favicon.svg?v=winnow-20261210', html)
        self.assertIn('rel="canonical" href="https://winnowwallet.com/research/"', html)
        self.assertEqual(html, launch['shared_shell'](ROOT, html, 'research/index.html'))

    def test_recording_dialog_shows_the_run(self):
        builder = runpy.run_path(str(ROOT / 'scripts/build-site'))
        manifest = {'network': 'regtest', 'screenshots': [
            dict(name=shots[0], width=1206, height=2622) for shots in builder['MODE_SHOTS'].values()]}
        dialog = launch['launch_recording'](builder['ci_media'](manifest, {}))
        self.assertIn('poster="screenshots/05-home-after-send.png"', dialog)
        self.assertIn('Private regtest · recorded by CI', dialog)
        self.assertIn('src="videos/wallet-journey.mp4"', dialog)
        self.assertIn('href="recording.html"', dialog)

    def test_error_page_keeps_fragments_local_at_any_depth(self):
        page = launch['render'](ROOT)['404.html']
        self.assertNotIn('<base ', page)
        self.assertIn('href="#main">Skip to content', page)
        self.assertIn('href="#top">Back to top', page)
        self.assertIn('id="top"', page)
        self.assertIn('src="/site-menu.js"', page)
        self.assertIn('href="/blog/index.html"', page)

    def test_shared_navigation_script_on_all_shells(self):
        pages = launch['render'](ROOT)
        pages['vaults.html'] = launch['shared_shell'](ROOT, (ROOT / 'docs/vaults.html').read_text(), 'vaults.html')
        for name, html in pages.items():
            if 'class="site-menu"' in html:
                self.assertEqual(html.count('site-menu.js" defer'), 1, name)
        self.assertIn('winnow-lockup-orange-paper.svg', pages['vaults.html'])
        self.assertIn('prefers-color-scheme: dark', pages['vaults.html'])

    def test_preserves_guide_content_and_refreshes_without_duplicate_styles(self):
        guide = '<html><head></head><body class="embedded"><header>Old navigation</header><main id="main"><h1>Guide</h1><p>Original content and <code>code</code>.</p></main><footer>Old footer</footer></body></html>'
        first = launch['shared_shell'](ROOT, guide, 'guide.html')
        self.assertIn('<main id="main"><h1>Guide</h1><p>Original content and <code>code</code>.</p></main>', first)
        self.assertIn('class="subpage embedded"', first)
        self.assertEqual(first, launch['shared_shell'](ROOT, first, 'guide.html'))
        self.assertEqual(first.count('data-shared-shell'), 1)
        self.assertIn('Network health', first)
        self.assertIn('Get Winnow', first)


if __name__ == '__main__':
    unittest.main()
