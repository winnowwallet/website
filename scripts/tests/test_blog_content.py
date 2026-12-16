"""Published article files drive the listing/feed without changing their content."""
from pathlib import Path
import runpy
import tempfile
import unittest
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
blog = runpy.run_path(str(ROOT / 'scripts/blog-content.py'))
launch = runpy.run_path(str(ROOT / 'scripts/build-launch.py'))


class BlogPublishingTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / 'docs/blog').mkdir(parents=True)
        for name in ('scripts', 'site'):
            (self.root / name).symlink_to(ROOT / name, target_is_directory=True)
        (self.root / 'docs/assets').symlink_to(ROOT / 'docs/assets', target_is_directory=True)
        (self.root / 'docs/sitemap.xml').write_text('''<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9"><url><loc>https://winnowwallet.com/</loc></url><url><loc>https://winnowwallet.com/blog/removed/</loc></url></urlset>''')

    def test_clean_sitemap_and_published_article_images(self):
        pages = launch['render'](ROOT)
        urls = [e.text for e in ET.fromstring(pages['sitemap.xml']).findall('.//{*}loc')]
        self.assertIn('https://winnowwallet.com/journeys', urls)
        self.assertFalse([url for url in urls if url.endswith('.html')])
        for slug in ('bitcoin-beyond-conspiracy-theories', 'dead-chain-peers',
                     'not-in-china-or-france', 'quantum-safe-locks',
                     'tailscale-workaround-tor-i2p', 'why-lightning-is-leaving-winnow'):
            path = {'dead-chain-peers': 'dead-chain-peers/census.png',
                    'quantum-safe-locks': 'share-card.png'}.get(slug, slug + '/share-card.png')
            html = pages[f'blog/{slug}/index.html']
            image = f'https://winnowwallet.com/images/blog/{path}'
            self.assertIn(f'property="og:image" content="{image}"', html)
            self.assertIn(f'name="twitter:image" content="{image}"', html)
            self.assertTrue((ROOT / 'docs/images/blog' / path).is_file())

    def article(self, slug='new-post', date='2026-12-10T12:00:00Z'):
        path = self.root / 'docs/blog' / slug / 'index.html'
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f'''<!doctype html><html><head><title>A &amp; B</title>
<meta name="description" content="An &amp; example &lt;summary&gt;.">
<meta property="article:published_time" content="{date}">
<link rel="canonical" href="https://winnowwallet.com/blog/{slug}/">
<link rel="stylesheet" href="article.css"><style>.authored{{color:coral}}</style>
</head><body><main id="main" class="article-main"><h1>A &amp; B</h1>
<p class="authored">Original <strong>words</strong>, <a href="../other/">relative link</a>.</p>
<img src="diagram.svg" alt="Original diagram"></main></body></html>''')
        return path

    def test_new_article_appears_in_listing_feed_and_sitemap(self):
        self.article()
        pages = launch['render'](self.root)
        self.assertIn('href="../blog/new-post/index.html"', pages['blog/index.html'])
        item = ET.fromstring(pages['blog/feed.xml']).find('channel/item')
        self.assertEqual(item.findtext('title'), 'A & B')
        self.assertEqual(item.findtext('description'), 'An & example <summary>.')
        self.assertEqual(item.findtext('link'), 'https://winnowwallet.com/blog/new-post/')
        self.assertIn('https://winnowwallet.com/blog/new-post/', pages['sitemap.xml'])
        self.assertIn('<loc>https://winnowwallet.com/</loc>', pages['sitemap.xml'])
        self.assertNotIn('/removed/', pages['sitemap.xml'])

    def test_article_content_and_authored_assets_survive_rebuilds(self):
        self.article()
        original = blog['published_posts'](self.root)[0]
        first = launch['render'](self.root)
        page = first[original['name']]
        self.assertIn(original['main'], page)
        self.assertIn('href="article.css"', page)
        self.assertIn('<style>.authored{color:coral}</style>', page)
        self.assertIn('src="diagram.svg"', page)
        for name, text in first.items():
            path = self.root / 'docs' / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text)
        self.assertEqual(first, launch['render'](self.root))

    def test_article_edits_update_listing_and_feed(self):
        path = self.article()
        path.write_text(path.read_text().replace('A &amp; B', 'A new title').replace(
            '</head>', '<meta property="article:modified_time" content="2026-12-11"></head>'))
        pages = launch['render'](self.root)
        self.assertIn('A new title', pages['blog/index.html'])
        self.assertIn('Updated Dec 11, 2026', pages['blog/index.html'])
        self.assertEqual(ET.fromstring(pages['blog/feed.xml']).findtext('channel/item/title'), 'A new title')

    def test_drafts_and_redirects_are_not_published(self):
        path = self.article()
        draft = self.root / 'drafts/unpublished/index.html'
        draft.parent.mkdir(parents=True)
        path.rename(draft)
        path.write_text('<html><head><meta http-equiv="refresh" content="0; url=/blog/"></head></html>')
        self.assertEqual(blog['published_posts'](self.root), [])

    def test_order_is_newest_first_and_removal_removes_feed_entry(self):
        old = self.article('old', '2026-09-01T00:00:00Z')
        self.article('new')
        self.assertEqual([p['name'] for p in blog['published_posts'](self.root)],
                         ['blog/new/index.html', 'blog/old/index.html'])
        old.unlink()
        feed = ET.fromstring(blog['feed'](blog['published_posts'](self.root)))
        self.assertEqual(len(feed.findall('channel/item')), 1)
        self.assertEqual(feed.findtext('channel/item/link'), 'https://winnowwallet.com/blog/new/')

    def test_invalid_metadata_fails_instead_of_silently_omitting_article(self):
        for before, after in [('2026-12-10T12:00:00Z', 'invalid'),
                              ('<h1>A &amp; B</h1>', ''),
                              ('content="An &amp; example &lt;summary&gt;."', 'content=""'),
                              ('/blog/new-post/', '/blog/wrong-slug/')]:
            with self.subTest(before=before):
                path = self.article()
                path.write_text(path.read_text().replace(before, after))
                with self.assertRaises(ValueError):
                    launch['render'](self.root)

    def test_review_links_do_not_leak_into_production_article(self):
        path = self.article()
        path.write_text(path.read_text().replace('../other/', 'http://127.0.0.1:8922/health/'))
        page = launch['render'](self.root)['blog/new-post/index.html']
        self.assertIn('https://census.winnowwallet.com/health/', page)
        self.assertNotIn('127.0.0.1', page)


if __name__ == '__main__':
    unittest.main()
