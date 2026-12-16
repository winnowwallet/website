"""Build the blog index and feed from published articles, without a network fetch.

Authors continue to edit docs/blog/<slug>/index.html. The article's main element
is preserved verbatim while the build refreshes the surrounding website shell.
Drafts outside docs/blog are never discovered.
"""
from calendar import month_abbr
from datetime import datetime, timezone
from email.utils import format_datetime
from html import escape
from html.parser import HTMLParser
import re
import xml.etree.ElementTree as ET

ORIGIN = 'https://winnowwallet.com'
BLOG = ORIGIN + '/blog/'
MAIN_SLOT = '<!--PUBLISHED-ARTICLE-MAIN-->'
HEAD_SLOT = '<!--PUBLISHED-ARTICLE-HEAD-->'


class Metadata(HTMLParser):
    def __init__(self):
        super().__init__()
        self.meta = {}
        self.links = {}
        self.title = []
        self.in_heading = False

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        if tag == 'meta':
            self.meta[attrs.get('property') or attrs.get('name')] = attrs.get('content', '')
        elif tag == 'link':
            self.links[attrs.get('rel')] = attrs.get('href', '')
        elif tag == 'h1':
            self.in_heading = True

    def handle_endtag(self, tag):
        if tag == 'h1':
            self.in_heading = False

    def handle_data(self, data):
        if self.in_heading:
            self.title.append(data)


def canonical_links(text):
    # The opt-in local review build rewrites these two destinations on output.
    return (text.replace('http://127.0.0.1:8922/', 'https://census.winnowwallet.com/')
                .replace('http://127.0.0.1:8923/', 'https://compare.winnowwallet.com/'))


def timestamp(value, name):
    try:
        parsed = datetime.fromisoformat(value.replace('Z', '+00:00'))
    except (AttributeError, TypeError, ValueError) as exc:
        raise ValueError(f'{name}: missing or invalid article date {value!r}') from exc
    return parsed.replace(tzinfo=timezone.utc) if parsed.tzinfo is None else parsed


def published_posts(root):
    posts = []
    for path in sorted((root / 'docs/blog').glob('*/index.html')):
        text = canonical_links(path.read_text())
        name = str(path.relative_to(root / 'docs'))
        meta = Metadata()
        meta.feed(text)
        heads = re.findall(r'<head\b[^>]*>(.*?)</head\s*>', text, flags=re.I | re.S)
        mains = re.findall(r'<main\b[^>]*>.*?</main\s*>', text, flags=re.I | re.S)
        if not mains and re.search(r'http-equiv=["\']refresh["\']', text, flags=re.I):
            continue
        if len(heads) != 1 or len(mains) != 1:
            raise ValueError(f'{name}: a published article needs one head and one main element')
        title = ''.join(meta.title).strip()
        description = meta.meta.get('description', '').strip()
        if not title or not description:
            raise ValueError(f'{name}: a published article needs an h1 and meta description')
        date = meta.meta.get('article:published_time', '')
        published = timestamp(date, name)
        modified = meta.meta.get('article:modified_time', '')
        if modified:
            timestamp(modified, name)
        url = BLOG + path.parent.name + '/'
        if meta.links.get('canonical', url).removesuffix('index.html').rstrip('/') != url.rstrip('/'):
            raise ValueError(f'{name}: canonical URL must match its published article path')
        def remove_shell_style(match):
            style = match[0]
            # Recognize the existing generated styles on the first migration;
            # later builds use an explicit marker. Preserve authored styles.
            managed = ('data-blog-shell' in match[1]
                       or ('@font-face{font-family:Degular;' in style and '.post-preview' in style)
                       or match[2].startswith('/* Compact reading layouts are independent'))
            return '' if managed else style
        head = re.sub(r'<style\b([^>]*)>(.*?)</style\s*>', remove_shell_style, heads[0], flags=re.I | re.S)
        # These shell-owned links are generated again with the correct nesting.
        head = re.sub(r'<link\b(?=[^>]*\brel=["\'](?:alternate|icon|shortcut icon|apple-touch-icon)["\'])[^>]*>', '', head, flags=re.I)
        # Whitespace outside the article is normalized to keep rebuilds stable.
        head = head.strip()
        if not meta.links.get('canonical'):
            head += f'<link rel="canonical" href="{url}">'
        main = mains[0]
        if not re.search(r'<main\b[^>]*\bid=', main, flags=re.I):
            main = re.sub(r'<main\b', '<main id="main"', main, count=1, flags=re.I)
        template = ('<!doctype html><html lang="en"><head>' + HEAD_SLOT
                    + '<link rel="alternate" type="application/rss+xml" title="Winnow blog" href="' + BLOG + 'feed.xml">'
                    + '<style data-blog-shell>/*INCLUDE:pages*/\n/*INCLUDE:site-shell*/\n/*INCLUDE:editorial*/</style></head>'
                    + '<body class="subpage editorial"><a class="skip" href="#main">Skip to content</a>'
                    + '<!--INCLUDE:site-header-->' + MAIN_SLOT
                    + '<!--INCLUDE:site-footer--><script>/*INCLUDE:pages-js*/</script></body></html>')
        posts.append(dict(name=name, title=title, description=description, date=date,
                          published=published, modified=modified, url=url,
                          head=head, main=main, template=template))
    return sorted(posts, key=lambda post: (post['published'], post['name']), reverse=True)


def listing(posts):
    cards = []
    for post in posts:
        date = f'<time datetime="{escape(post["date"], quote=True)}">{post["date"][:10]}</time>'
        if post['modified']:
            updated = timestamp(post['modified'], post['name'])
            label = f'{month_abbr[updated.month]} {updated.day}, {updated.year}'
            date = f'<div class="post-date">{date}<span>Updated {label}</span></div>'
        href = escape(post['name'], quote=True)
        cards.append('<article class="post-preview"><div class="post-preview-copy">' + date
                     + f'<h2><a href="{href}">{escape(post["title"], quote=False)}</a></h2>'
                     + f'<p>{escape(post["description"], quote=False)}</p>'
                     + f'<a class="read-more" href="{href}">Read article →</a></div></article>')
    return ''.join(cards)


def feed(posts):
    rss = ET.Element('rss', version='2.0')
    channel = ET.SubElement(rss, 'channel')
    for key, value in [('title', 'Winnow blog'), ('link', BLOG),
                       ('description', 'Wallet engineering and field reports by Alex Newman.')]:
        ET.SubElement(channel, key).text = value
    for post in posts:
        item = ET.SubElement(channel, 'item')
        for key, value in [('title', post['title']), ('link', post['url']), ('guid', post['url']),
                           ('description', post['description']),
                           ('pubDate', format_datetime(post['published'].astimezone(timezone.utc), usegmt=True))]:
            ET.SubElement(item, key).text = value
    ET.indent(rss, space='  ')
    return ET.tostring(rss, encoding='utf-8', xml_declaration=True).decode() + '\n'


def sitemap(root, posts):
    path = root / 'docs/sitemap.xml'
    if not path.exists():
        return None
    namespace = 'http://www.sitemaps.org/schemas/sitemap/0.9'
    ET.register_namespace('', namespace)
    tree = ET.fromstring(path.read_text())
    tag = lambda name: '{' + namespace + '}' + name
    for entry in list(tree):
        location = entry.findtext(tag('loc'), '')
        if location.startswith(BLOG) and location != BLOG:
            tree.remove(entry)
        elif location.startswith(ORIGIN + '/') and location.endswith('.html'):
            # The host redirects static files to clean public routes.
            suffix = 'index.html' if location.endswith('/index.html') else '.html'
            entry.find(tag('loc')).text = location[:-len(suffix)]
    for post in posts:
        entry = ET.SubElement(tree, tag('url'))
        ET.SubElement(entry, tag('loc')).text = post['url']
    ET.indent(tree, space='  ')
    return ET.tostring(tree, encoding='utf-8', xml_declaration=True).decode() + '\n'
