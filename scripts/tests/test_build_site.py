import hashlib
import html
from html.parser import HTMLParser
import importlib.machinery
import importlib.util
import json
import re
from pathlib import Path
import tempfile
import unittest
import unittest.mock

loader = importlib.machinery.SourceFileLoader("build_site", str(Path(__file__).parents[1] / "build-site"))
spec = importlib.util.spec_from_loader(loader.name, loader)
site = importlib.util.module_from_spec(spec)
loader.exec_module(site)

class JourneyInventoryTests(unittest.TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "docs").mkdir()
        self.journeys = [{"id": "receive", "section": "everyday", "tests": ["test01Receive"]}]

    def load(self):
        (self.root / "docs/journeys.json").write_text(json.dumps(self.journeys))
        return site.load_journeys(self.root)

    def test_duplicate_journey_is_rejected(self):
        self.load()
        self.journeys.append(dict(self.journeys[0]))
        with self.assertRaisesRegex(ValueError, "duplicate or invalid"):
            self.load()

    def test_a_guide_must_exist(self):
        self.journeys[0]["guide"] = "/vaults"
        with self.assertRaisesRegex(ValueError, "missing local guide"):
            self.load()
        (self.root / "docs/vaults.html").write_text("<p>the signing guide</p>")
        self.load()


SHA = "0123456789abcdef0123456789abcdef01234567"
RUN = "https://github.com/winnowwallet/winnow/actions/runs/42"


class CIMediaTests(unittest.TestCase):
    """docs/journey-provenance.json version 2: the wallet CI's media drive the pages."""

    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        self.root = Path(self.temporary.name)
        (self.root / "docs/videos").mkdir(parents=True)
        (self.root / "docs/screenshots").mkdir(parents=True)
        self.shots = [("01-onboarding", "testCreateReceiveSendConfirm"),
                      ("05-home-after-send", "testCreateReceiveSendConfirm"),
                      ("24-multisig-transactions", "testMultisigTwoOfThreeWithRecovery"),
                      ("21-multisig-funded", "testMultisigTwoOfThreeWithRecovery"),
                      ("34-ledger-confirmed", "testLedgerPairVerifySpend"),
                      ("41-silent-confirmed", "testFutureJourney")]
        self.evidence = {
            "version": 2, "source_sha": SHA, "run_url": RUN, "branch": "main", "network": "regtest",
            "test": "WinnowLeanUITests", "result": "passed", "test_seconds": 30.5,
            "device": {"name": "iPhone 17 Pro", "os": "iOS 26.5"},
            "tests": [{"name": name, "result": "passed", "seconds": 7.625} for name in
                      ["testCreateReceiveSendConfirm", "testMultisigTwoOfThreeWithRecovery",
                       "testLedgerPairVerifySpend", "testFutureJourney"]],
            "screenshots": [self.media(f"screenshots/{name}.png", b"\x89PNG\r\n\x1a\n" + name.encode(),
                                       name=name, test=test, width=1179, height=2556)
                            for name, test in self.shots],
            "video": self.media(site.VIDEO_PATH, b"recording fixture", width=720, height=1562,
                                duration_seconds=31.25, path=site.VIDEO_PATH),
            "original_video": {"width": 1179, "height": 2556, "duration_seconds": 31.3, "bytes": 1000},
        }
        self.journeys = [{"id": "send", "section": "everyday", "tests": ["test01CreateReceiveSendConfirm"],
                          "screenshots": {"01-onboarding": "Create a wallet",
                                          "05-home-after-send": "History keeps the receipt"}}]
        self.save()

    def media(self, relative, data, **entry):
        (self.root / "docs" / relative).write_bytes(data)
        return dict(entry, bytes=len(data), sha256=hashlib.sha256(data).hexdigest())

    def save(self):
        (self.root / "docs/journeys.json").write_text(json.dumps(self.journeys))
        (self.root / site.MANIFEST).write_text(json.dumps(self.evidence))

    def build(self):
        manifest = site.load_manifest(self.root)
        _, captions = site.load_journeys(self.root)
        media = site.ci_media(manifest, captions)
        return site.homepage(media), site.recording_page(manifest, media["poster"])

    def test_gallery_is_the_manifest_in_order_grouped_by_test(self):
        homepage, _ = self.build()
        gallery = homepage.split('id="screens"', 1)[1].split('</details>', 1)[0]
        self.assertEqual(re.findall(r'<img src="screenshots/([a-z0-9-]+)\.png"', gallery),
                         [name for name, _ in self.shots])
        self.assertEqual(re.findall(r"<h3>(.*?)</h3>", gallery),
                         ["An ordinary payment", "Two of three, and the recovery path", "A Ledger as the second key",
                          "Future journey"])
        captions = re.findall(r"<figcaption>(.*?)</figcaption>", gallery)
        # journeys.json captions, else the name in words
        self.assertEqual(captions, ["Create a wallet", "History keeps the receipt", "Multisig transactions",
                                    "Multisig funded", "Ledger confirmed", "Silent confirmed"])
        self.assertIn('width="1179" height="2556"', gallery)
        self.assertIn("Explore all 6 screens", gallery)

    def test_hero_and_poster_come_from_the_manifest(self):
        homepage, recording = self.build()
        hero = homepage.split('class="wallet-screens"', 1)[1].split('</section>', 1)[0]
        self.assertEqual(re.findall(r'<img src="screenshots/([a-z0-9-]+)\.png"', hero),
                         ["05-home-after-send", "34-ledger-confirmed", "21-multisig-funded"])
        self.assertNotIn("MuSig2", homepage)
        self.assertIn("2-of-2 · 2 signatures", homepage)
        self.assertIn("RECORDED BY CI ON REGTEST", homepage)
        self.assertIn('poster="/screenshots/05-home-after-send.png"', homepage)
        self.assertIn('poster="/screenshots/05-home-after-send.png"', recording)
        for mode in ("everyday", "both", "shared"):
            self.assertIn(f'id="screen-{mode}"', homepage)

    def assert_same_html_elements(self, before, after):
        class Elements(HTMLParser):
            def __init__(self, page):
                super().__init__()
                self.elements = []
                self.feed(page)

            def handle_starttag(self, tag, attrs):
                self.elements.append((tag, attrs))

        self.assertEqual(Elements(before).elements, Elements(after).elements)

    def test_manifest_network_is_rendered_as_plain_text(self):
        before = self.build()
        marker = '<b data-probe="network">main & test</b>'
        self.evidence["network"] = marker
        self.save()
        homepage, recording = self.build()
        self.assertIn("RECORDED BY CI ON " + html.escape(marker.upper()), homepage)
        self.assertIn(html.escape(marker), recording)
        for original, rendered in zip(before, (homepage, recording)):
            self.assert_same_html_elements(original, rendered)

    def test_original_recording_dimensions_are_rendered_as_plain_text(self):
        before = self.build()
        for field in ("width", "height"):
            with self.subTest(field=field):
                original = self.evidence["original_video"][field]
                marker = f'<b data-probe="{field}">123 & 456</b>'
                self.evidence["original_video"][field] = marker
                self.save()
                homepage, recording = self.build()
                self.assertIn(html.escape(marker), recording)
                for previous, rendered in zip(before, (homepage, recording)):
                    self.assert_same_html_elements(previous, rendered)
                self.evidence["original_video"][field] = original

    def test_checked_section_is_the_run(self):
        homepage, _ = self.build()
        checked = homepage.split('id="checked"', 1)[1].split("</section>", 1)[0]
        tests = re.findall(r'<code>(test[A-Za-z0-9]+)</code>', checked)
        self.assertEqual(tests, [test["name"] for test in self.evidence["tests"]])
        self.assertIn("A Ledger as the second key", checked)
        self.assertIn("Future journey", checked)  # a test with no heading gets its name in words
        self.assertIn(f'/commit/{SHA}"><code>{SHA[:7]}</code>', checked)
        self.assertIn(f'href="{RUN}"', checked)
        self.assertIn("iPhone 17 Pro · iOS 26.5", checked)
        self.assertIn("2 screens", checked)  # the ordinary payment's two captures
        self.assertIn("8 s", checked)
        self.assertEqual(checked.count('class="test-result">passed<'), 4)
        self.assertIn('href="#checked">Evidence', homepage)

    def test_lean_section_names_the_source_and_framework(self):
        homepage, _ = self.build()
        lean = homepage.split('id="lean"', 1)[1].split("</section>", 1)[0]
        for link in ("https://github.com/winnowwallet/winnow-lean", "https://leannative.com", "/architecture"):
            self.assertIn(f'href="{link}', lean)

    def test_durations_are_said_in_minutes(self):
        self.assertEqual(site.duration(58.4), "58 s")
        self.assertEqual(site.duration(618.306), "10 min 18 s")

    def test_a_mode_without_a_screenshot_stops_the_build(self):
        self.evidence["screenshots"] = [s for s in self.evidence["screenshots"] if s["name"] != "34-ledger-confirmed"]
        self.save()
        with self.assertRaisesRegex(ValueError, "the run has none of 34-ledger-confirmed"):
            self.build()

    def test_recording_page_shows_the_run_tests_and_device(self):
        _, recording = self.build()
        self.assertIn(f'<a href="{RUN}">this successful CI run</a>', recording)
        self.assertIn("iPhone 17 Pro simulator (iOS 26.5)", recording)
        self.assertIn(f"https://github.com/winnowwallet/winnow/commit/{SHA}", recording)
        self.assertIn("<code>main</code>", recording)
        self.assertEqual(recording.count("<li><code>test"), 4)
        self.assertIn("<code>testLedgerPairVerifySpend</code>: passed, 7.625 seconds", recording)
        self.assertIn("720 × 1562, 31.250 seconds, 17 bytes", recording)
        self.assertIn(f'<source src="/{site.VIDEO_PATH}" type="video/mp4">', recording)

    def test_build_is_deterministic(self):
        self.assertEqual(self.build(), self.build())

    def test_a_failed_test_is_rejected(self):
        self.evidence["tests"][1]["result"] = "failed"
        self.save()
        with self.assertRaisesRegex(ValueError, "did not pass: testMultisigTwoOfThreeWithRecovery"):
            site.load_manifest(self.root)

    def test_a_missing_or_changed_file_is_rejected(self):
        (self.root / "docs/screenshots/21-multisig-funded.png").write_bytes(b"\x89PNG\r\n\x1a\nother")
        with self.assertRaisesRegex(ValueError, "21-multisig-funded.png does not match"):
            site.load_manifest(self.root)
        (self.root / "docs/screenshots/21-multisig-funded.png").unlink()
        with self.assertRaisesRegex(ValueError, "missing screenshots/21-multisig-funded.png"):
            site.load_manifest(self.root)

    def test_a_manifest_without_video_is_rejected(self):
        self.evidence["video"] = None
        self.save()
        with self.assertRaisesRegex(ValueError, "no video"):
            site.load_manifest(self.root)

    def test_an_unresolved_lfs_video_is_rejected(self):
        data = b"version https://git-lfs.github.com/spec/v1\noid sha256:00\n"
        self.evidence["video"] = self.media(site.VIDEO_PATH, data, width=1, height=1, duration_seconds=1)
        self.save()
        with self.assertRaisesRegex(ValueError, "unresolved LFS pointer"):
            site.load_manifest(self.root)

    def test_a_screenshot_naming_an_unlisted_test_is_rejected(self):
        self.evidence["screenshots"][0]["test"] = "testNeverRan"
        self.save()
        with self.assertRaisesRegex(ValueError, "names a test the run does not list"):
            site.load_manifest(self.root)

    def test_a_screenshot_captioned_twice_is_rejected(self):
        self.journeys.append({"id": "again", "section": "everyday", "tests": [],
                              "screenshots": {"01-onboarding": "Again"}})
        self.save()
        with self.assertRaisesRegex(ValueError, "already captioned"):
            site.load_journeys(self.root)

    def test_another_manifest_version_is_rejected(self):
        (self.root / site.MANIFEST).write_text(json.dumps({"version": 1}))
        with self.assertRaisesRegex(ValueError, "not version 2"):
            site.load_manifest(self.root)

    def test_without_media_only_check_runs(self):
        (self.root / site.MANIFEST).unlink()
        argv = ["build-site", "--root", str(self.root)]
        with unittest.mock.patch("sys.argv", argv), self.assertRaisesRegex(SystemExit, "fetch-journey-media"):
            site.main()
        with unittest.mock.patch("sys.argv", argv + ["--check"]):
            site.main()
        self.assertFalse((self.root / "docs/index.html").exists())

    def test_main_check_detects_stale_pages(self):
        argv = ["build-site", "--root", str(self.root)]
        with unittest.mock.patch("sys.argv", argv):
            site.main()
        with unittest.mock.patch("sys.argv", argv + ["--check"]):
            site.main()
        self.evidence["tests"][0]["seconds"] = 8.0
        self.save()
        with unittest.mock.patch("sys.argv", argv + ["--check"]), self.assertRaises(SystemExit):
            site.main()

    def test_lean_journeys_have_headings_and_captions(self):
        expected_tests = [
            "testCreateReceiveSendConfirm",
            "testLedgerPairVerifySpend",
            "testLedgerCardTwoOfTwo",
            "testMultisigTwoOfThreeWithRecovery",
            "testFeeBumpReplaceConfirm",
            "testRetryAfterNoPeers",
            "testShippedCensus",
            "testSilentPaymentSend",
            "testSpentElsewhere",
            "testCardForOnePerson",
            "testCardRestoreFromBackup",
            "testSegwitMultisigJoinSign",
            "testAccountFollowsDevices",
            "testTwoWalletsOneDevice",
        ]
        for test_name in expected_tests:
            self.assertIn(test_name, site.TEST_HEADINGS)
        journeys, captions = site.load_journeys(site.ROOT)
        self.assertNotIn("50-card-for-dana", captions)
        self.assertNotIn("51-card-payments-from-dana", captions)
        self.assertIn("50-fee-bump-review", captions)
        self.assertIn("51-fee-bump-confirmed", captions)
        new_shots = [
            ("70-card-for-dana-address", "testCardForOnePerson"),
            ("71-card-for-dana-card", "testCardForOnePerson"),
            ("72-card-payer-review", "testCardForOnePerson"),
            ("73-card-payments-from-dana", "testCardForOnePerson"),
            ("74-card-address-rotated", "testCardForOnePerson"),
            ("75-card-coins-spent", "testCardForOnePerson"),
            ("76-card-restore-icloud", "testCardRestoreFromBackup"),
            ("77-card-restore-found", "testCardRestoreFromBackup"),
            ("78-card-restore-spent", "testCardRestoreFromBackup"),
            ("80-segwit-join", "testSegwitMultisigJoinSign"),
            ("81-segwit-funded", "testSegwitMultisigJoinSign"),
            ("82-segwit-review", "testSegwitMultisigJoinSign"),
            ("83-segwit-signed", "testSegwitMultisigJoinSign"),
            ("84-segwit-confirmed", "testSegwitMultisigJoinSign"),
            ("85-devices-first", "testAccountFollowsDevices"),
            ("86-devices-second-watching", "testAccountFollowsDevices"),
            ("87-devices-watch-only", "testAccountFollowsDevices"),
            ("88-devices-ledger-sync", "testAccountFollowsDevices"),
            ("90-profiles-one", "testTwoWalletsOneDevice"),
            ("91-profiles-add", "testTwoWalletsOneDevice"),
            ("92-profiles-two-renamed", "testTwoWalletsOneDevice"),
            ("93-profiles-inactive-funded", "testTwoWalletsOneDevice"),
            ("94-profiles-one-signature", "testTwoWalletsOneDevice"),
            ("95-profiles-switched", "testTwoWalletsOneDevice"),
            ("96-profiles-two-signatures", "testTwoWalletsOneDevice"),
        ]
        for shot_name, _ in new_shots:
            self.assertIn(shot_name, captions)
        manifest = {"screenshots": [{"name": name, "test": test, "width": 1179, "height": 2556}
                                    for name, test in new_shots]}
        acts = site.ci_acts(manifest, captions)
        self.assertEqual([heading for heading, _ in acts], [
            site.TEST_HEADINGS["testCardForOnePerson"],
            site.TEST_HEADINGS["testCardRestoreFromBackup"],
            site.TEST_HEADINGS["testSegwitMultisigJoinSign"],
            site.TEST_HEADINGS["testAccountFollowsDevices"],
            site.TEST_HEADINGS["testTwoWalletsOneDevice"],
        ])
        rendered_captions = [caption for _, shots in acts for _, caption, _, _ in shots]
        self.assertEqual(rendered_captions, [captions[name] for name, _ in new_shots])

if __name__ == "__main__":
    unittest.main()
