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
                'screenshots': [dict(name=s['ciCapture']['name'] + '-' + style, test=s['ciCapture']['test'],
                                     width=1206, height=2622, sha256='b' * 64)
                                for s in MAPPING.values() for style in ('dark', 'light')]}

    def test_eight_sections_use_their_distinct_named_capture(self):
        rendered = sources(launch['native_screens'](ROOT, self.manifest()))
        self.assertEqual(len(rendered), 8)
        self.assertEqual(len({s['nativeCapture']['dark'] for s in rendered.values()}), 8)
        for key, source in rendered.items():
            self.assertEqual(source['nativeCapture']['dark'],
                             'screenshots/' + MAPPING[key]['ciCapture']['name'] + '-dark.png?v=' + 'b' * 16)

    def test_each_theme_uses_its_own_native_capture(self):
        for source in sources(launch['native_screens'](ROOT, self.manifest())).values():
            self.assertNotEqual(source['nativeCapture']['dark'], source['nativeCapture']['light'])
            self.assertIn('-dark.png?', source['nativeCapture']['dark'])
            self.assertIn('-light.png?', source['nativeCapture']['light'])

    def test_no_manifest_keeps_all_local_variants(self):
        rendered = sources(launch['native_screens'](ROOT))
        for key in MAPPING:
            self.assertEqual(rendered[key]['nativeCapture'], MAPPING[key]['nativeCapture'])

    def test_missing_capture_only_retains_its_own_fallback(self):
        manifest = self.manifest()
        manifest['screenshots'] = [s for s in manifest['screenshots']
                                   if s['name'] != MAPPING['backup']['ciCapture']['name'] + '-light']
        rendered = sources(launch['native_screens'](ROOT, manifest))
        self.assertEqual(rendered['backup']['nativeCapture'], MAPPING['backup']['nativeCapture'])
        self.assertTrue(rendered['home']['nativeCapture']['dark'].startswith('screenshots/'))

    def test_wrong_test_or_device_shape_cannot_replace_the_reviewed_frame(self):
        for change in ({'test': 'testUnrelated'}, {'width': 640, 'height': 640}):
            manifest = self.manifest()
            manifest['screenshots'][0].update(change)
            rendered = sources(launch['native_screens'](ROOT, manifest))
            self.assertEqual(rendered['home']['nativeCapture'], MAPPING['home']['nativeCapture'])

    def test_fork_failed_run_or_non_main_cannot_supply_homepage_images(self):
        for change in ({'branch': 'proposal'}, {'result': 'failed'},
                       {'run_url': 'https://github.com/elsewhere/app/actions/runs/42'}):
            manifest = self.manifest()
            manifest.update(change)
            with self.assertRaises(ValueError):
                launch['native_screens'](ROOT, manifest)

    def test_legacy_unsuffixed_images_do_not_masquerade_as_both_themes(self):
        manifest = self.manifest()
        manifest['screenshots'] = [dict(s, name=s['name'].removesuffix('-dark'))
                                   for s in manifest['screenshots'] if s['name'].endswith('-dark')]
        rendered = sources(launch['native_screens'](ROOT, manifest))
        for key in MAPPING:
            self.assertEqual(rendered[key]['nativeCapture'], MAPPING[key]['nativeCapture'])

    def test_invalid_light_member_rejects_the_entire_pair(self):
        manifest = self.manifest()
        manifest['screenshots'][1]['test'] = 'testUnrelated'
        rendered = sources(launch['native_screens'](ROOT, manifest))
        self.assertEqual(rendered['home']['nativeCapture'], MAPPING['home']['nativeCapture'])

    def test_content_hash_changes_the_image_url(self):
        manifest = self.manifest()
        first = sources(launch['native_screens'](ROOT, manifest))['home']['nativeCapture']['dark']
        manifest['screenshots'][0]['sha256'] = 'c' * 64
        second = sources(launch['native_screens'](ROOT, manifest))['home']['nativeCapture']['dark']
        self.assertNotEqual(first, second)


class LaunchEvidenceTests(unittest.TestCase):
    def test_bundled_record_is_identified_as_archived(self):
        html = launch['render'](ROOT)['index.html']
        self.assertIn('This archived run', html)
        self.assertIn('RECORDED APP TESTS', html)
        self.assertNotIn('The screens above come from the newest run', html)
        self.assertEqual(html.count('id="checked"'), 1)

    def test_supplied_run_drives_evidence_and_escapes_displayed_metadata(self):
        manifest = json.loads((ROOT / 'docs/assets/journey-provenance.json').read_text())
        manifest['device']['name'] = '<script>device</script>'
        manifest['normalized_at'] = '2026-12-08T12:00:00+00:00'
        html = launch['render'](ROOT, manifest)['index.html']
        self.assertIn('2026-12-08', html)
        self.assertIn('&lt;script&gt;device&lt;/script&gt;', html)
        self.assertNotIn('<script>device</script>', html)
        self.assertNotIn('This archived run', html)
        self.assertIn(manifest['run_url'], html)
        for test in manifest['tests']:
            self.assertIn(test['name'], html)

    def test_summary_counts_follow_the_supplied_record(self):
        manifest = json.loads((ROOT / 'docs/assets/journey-provenance.json').read_text())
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

    def test_recording_keeps_published_and_verified_local_media_distinct(self):
        published = launch['launch_recording']()
        self.assertIn('src="https://winnowwallet.com/videos/wallet-journey.mp4"', published)
        self.assertIn('href="https://winnowwallet.com/recording"', published)
        manifest = {'network': 'regtest', 'screenshots': [{'name': 'recorded-poster'}]}
        local = launch['launch_recording'](manifest)
        self.assertIn('src="videos/wallet-journey.mp4"', local)
        self.assertIn('poster="screenshots/recorded-poster.png"', local)
        self.assertIn('href="recording.html"', local)
        self.assertNotIn('https://winnowwallet.com/videos/', local)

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
