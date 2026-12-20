"""Build character directories and clip pages from the published catalog."""
import json
import re
import sys
from collections import defaultdict
from dataclasses import dataclass, field
from html import escape
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit

SITE = "https://nitrotwixtor.com"
VIDEO_ID = re.compile(r"^[\w-]{11}$", re.ASCII)
EDIT = re.compile(r"\b(?:amv|edits?|editz|bts|behind the scenes)\b", re.I)
PACK = re.compile(r"\b(?:twixtors?|scene[- ]?packs?|raw clips?|slo[- ]mo)\b", re.I)
PLAYBACK_TITLE = re.compile(r"\b(?:amv\s*[/\-]\s*edit|edit\s*[/\-]\s*amv)\b", re.I)
HTML_END = re.compile(r"</(?:body|html)\s*>", re.I)
HEAD_END = re.compile(r"</head\s*>", re.I)
INSERT = re.compile(r'<div\b[^>]*class=["\'][^"\']*\bsearch-container\b[^"\']*["\'][^>]*>[\s\S]*?</div\s*>', re.I)
FOOTER_START = re.compile(r"<footer\b", re.I)
NAMES_CSS = '<link rel="stylesheet" href="/character-pages.css?v=4">'


def youtube_id(url):
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    path = parts.path.strip("/").split("/")
    if host == "youtu.be":
        candidate = path[0]
    elif host.removeprefix("www.").removeprefix("m.") in {"youtube.com", "youtube-nocookie.com"}:
        match = re.search(r"(?:^|&)v=([^&]+)", parts.query)
        candidate = match[1] if match else path[-1] if path[0] in {"embed", "shorts"} else ""
    else:
        return ""
    return candidate if VIDEO_ID.fullmatch(candidate) else ""


@dataclass
class Clip:
    title: str = ""
    video: str = ""
    cover: str = ""
    links: dict = field(default_factory=dict)

    @property
    def key(self):
        return self.video or next(iter(self.links), "")

    @property
    def is_pack(self):
        return self.key and self.title and not PLAYBACK_TITLE.search(self.title) and (
            PACK.search(self.title) or not EDIT.search(self.title)
        )


class Cards(HTMLParser):
    def __init__(self, path, source):
        super().__init__(convert_charrefs=True)
        self.base = SITE + "/" + quote(path)
        self.root = None
        self.depth = 0
        self.clip = None
        self.heading = None
        self.anchor = None
        self.clips = []
        self.feed(source)
        self.close()

    def handle_starttag(self, tag, attributes):
        attrs = dict(attributes)
        classes = (attrs.get("class") or "").split()
        if self.clip is None:
            if tag in {"div", "article", "li"} and "card" in classes and "category-card" not in classes:
                self.root, self.depth, self.clip = tag, 1, Clip()
            return
        if tag == self.root:
            self.depth += 1
        if tag in {"h2", "h3", "h4"} and not self.clip.title:
            self.heading = []
        if tag in {"iframe", "a", "button"}:
            url = attrs.get("src") or attrs.get("href") or ""
            candidate = youtube_id(url) or (attrs.get("data-video") or "")
            if VIDEO_ID.fullmatch(candidate):
                self.clip.video = self.clip.video or candidate
        if tag == "img" and not self.clip.cover:
            src = attrs.get("src") or ""
            if src:
                self.clip.cover = urljoin(self.base, src)
        if tag == "a":
            href = attrs.get("href") or ""
            host = urlsplit(href).hostname or ""
            sponsored = "sponsored" in (attrs.get("rel") or "").split()
            if not sponsored and href.startswith(("http://", "https://")) and not youtube_id(href) and (
                "download-btn" in classes or host in {"t.me", "telegram.me", "drive.google.com"}
            ):
                self.anchor = (href, [])

    def handle_data(self, text):
        if self.heading is not None:
            self.heading.append(text)
        if self.anchor is not None:
            self.anchor[1].append(text)

    def handle_endtag(self, tag):
        if self.clip is None:
            return
        if tag in {"h2", "h3", "h4"} and self.heading is not None:
            self.clip.title = " ".join("".join(self.heading).split())
            self.heading = None
        if tag == "a" and self.anchor is not None:
            href, parts = self.anchor
            label = " ".join("".join(parts).split())
            self.clip.links.setdefault(href, label or "Download")
            self.anchor = None
        if tag == self.root:
            self.depth -= 1
            if self.depth == 0:
                if self.clip.key:
                    self.clips.append(self.clip)
                self.root, self.clip, self.heading, self.anchor = None, None, None, None


def asset(url):
    return url.removeprefix(SITE) if url.startswith(SITE + "/") else url


def href(path):
    return "/" + quote(path)


def clip_image(clip):
    if clip.cover:
        return asset(clip.cover)
    if clip.video:
        return f"https://i.ytimg.com/vi/{clip.video}/hqdefault.jpg"
    return ""


def tile_image(path, name, clips, overrides, page_covers):
    if path in overrides:
        return overrides[path]
    if path in page_covers:
        return page_covers[path]

    full_name = name.partition(" / ")[0].partition(" � ")[0].casefold()

    def rank(clip):
        title = clip.title.casefold()
        return title.startswith(full_name), full_name in title, clip_image(clip).startswith("/")

    return next((image for clip in sorted(clips, key=rank, reverse=True)
                 if (image := clip_image(clip))), "")


def clip_card(clip):
    title = escape(re.sub(r"\bHomlander\b", "Homelander", clip.title, flags=re.I))
    video_link = ""
    media = ""
    card_id = ""
    if clip.video:
        id_ = clip.video
        card_id = f' id="clip-{id_}"'
        video_link = f'<a class="btn-secondary" href="https://www.youtube.com/watch?v={id_}">Watch on YouTube</a>'
        media = (f'<div class="video-wrapper"><iframe src="https://www.youtube-nocookie.com/embed/{id_}" '
                 f'title="{title}" loading="lazy" allowfullscreen></iframe></div>')
    elif clip.cover:
        media = f'<img src="{escape(asset(clip.cover))}" alt="" width="640" height="360" loading="lazy">'
    downloads = "\n".join(
        f'<a class="download-btn" href="{escape(url)}" target="_blank" rel="noopener">{escape(label)}</a>'
        for url, label in clip.links.items()
    )
    return f'<article class="card nt-character-clip"{card_id}>\n{media}\n<h3>{title}</h3>\n{video_link}\n{downloads}\n</article>'


def character_page(character, group, clips):
    title = escape(character["name"])
    franchise = escape(group["name"])
    path = href(character["path"])
    home = href(group["pages"][0])
    section = group["category"].partition(" � ")[0].lower()
    nav = "".join(
        f'<a href="{url}"{" class=active" if label.lower() == section else ""}>{label}</a>'
        for label, url in {
            "Home": "/", "Movies": "/movies.html", "Anime": "/anime.html",
            "Series": "/series.html", "Sports": "/sports.html", "Cars": "/cars.html"
        }.items()
    )
    cards = "\n".join(clip_card(clip) for clip in clips)
    return f'''<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{title} Twixtors | NitroTwixtor</title>
  <meta name="description" content="Browse {title} Twixtors and scenepacks from {franchise}.">
  <link rel="canonical" href="{SITE}{path}">
  <link rel="stylesheet" href="/style.css?v=detail-layout-1">
  {NAMES_CSS}
</head>
<body data-nt-character-page data-nt-generated>
  <header><h1>{title} · {franchise}</h1></header>
  <nav aria-label="Main navigation">{nav}</nav>
  <div class="section-head"><a class="btn-secondary" href="{home}#characters">All {franchise} Characters</a></div>
  <div class="search-container"><input type="search" id="searchInput" aria-label="Search entire website" placeholder="Search Twixtors"></div>
  <main class="grid" aria-label="{title} Twixtors">
{cards}
  </main>
  <script defer src="/site-search.js?v=characters-1"></script>
</body>
</html>
'''


def add_css(source):
    source = re.sub(r'<link rel="stylesheet" href="/character-pages[.]css[?]v=\\d+">', NAMES_CSS, source)
    if NAMES_CSS in source:
        return source
    return HEAD_END.sub(lambda m: NAMES_CSS + "\n" + m[0], source, count=1)


def directory_tile(path, name, image):
    thumbnail = (f'<img src="{escape(image)}" alt="" width="384" height="216" loading="lazy" decoding="async">'
                 if image else "")
    return f'<li><a href="{href(path)}">{thumbnail}<span>{escape(name)}</span></a></li>'


def add_directory(source, characters):
    tiles = "\n".join(directory_tile(path, name, image) for path, (name, image) in characters.items())
    directory = (
        '<section class="nt-character-directory" id="characters" aria-labelledby="browse-characters">'
        '<h2 id="browse-characters">Choose a character</h2>'
        '<div class="nt-character-filter" hidden>'
        '<label>Filter characters <input type="search" placeholder="Enter a character name" autocomplete="off"></label>'
        '<span role="status"></span></div>'
        f'<ul>{tiles}</ul></section>'
        '<script defer src="/character-browser.js?v=4"></script>'
    )
    search = INSERT.search(source)
    if search:
        source = source[:search.end()] + "\n" + directory + source[search.end():]
    else:
        anchor = re.search(r"</nav\s*>|</header\s*>", source, re.I)
        if not anchor:
            raise ValueError("Missing navigation on character hub")
        source = source[:anchor.end()] + "\n" + directory + source[anchor.end():]
    return add_css(source)


def matched_clips(character, cards):
    aliases = "|".join(character["aliases"])
    pattern = re.compile(rf"(?<!\w)(?:{aliases})(?!\w)", re.I)
    chosen = {}
    matched_sources = set()
    for path, clips in cards.items():
        for clip in clips:
            if not clip.is_pack or not pattern.search(clip.title):
                continue
            matched_sources.add(path)
            if clip.key not in chosen:
                chosen[clip.key] = Clip(clip.title, clip.video, clip.cover, dict(clip.links))
            else:
                for url, label in clip.links.items():
                    chosen[clip.key].links.setdefault(url, label)
    return list(chosen.values()), matched_sources


def install(site, rules):
    groups = json.loads(rules.read_text(encoding="utf-8"))
    pages = {p.relative_to(site).as_posix(): p.read_text(encoding="utf-8") for p in site.rglob("*.html")}
    # Regenerate committed fallback pages and refresh directories on every build.
    static = {path for path, source in pages.items() if '<body data-nt-character-page data-nt-generated>' in source}
    for path in static:
        del pages[path]
    for path, source in list(pages.items()):
        pages[path] = re.sub(r'<section class="nt-character-directory".*?</section>\s*<script defer src="/character-browser[.]js[^"]*"></script>\s*', '', source, flags=re.S)
    covers_path = rules.with_name("character-covers.json")
    overrides = json.loads(covers_path.read_text(encoding="utf-8")) if covers_path.is_file() else {}
    for path, image in overrides.items():
        if not image.startswith("/character-thumbnails/") or not (site / image.lstrip("/")).is_file():
            raise ValueError(f"Missing character thumbnail for {path}: {image}")
    index_path = site / "site-search.js"
    script = index_path.read_text(encoding="utf-8")
    index = re.search(r"(?m)(const SITE_INDEX = )(\[.*\]);", script)
    if not index:
        raise ValueError("Missing SITE_INDEX")
    entries = json.loads(index[2])
    page_covers = {}
    for entry in entries:
        link = urlsplit(entry["u"])
        image = urlsplit(entry.get("i") or "")
        if link.fragment or image.netloc or not image.path:
            continue
        filename = unquote(image.path).lstrip("/")
        if (site / filename).is_file():
            page_covers.setdefault(unquote(link.path).lstrip("/"), href(filename))
    for group in groups:
        for character in group["characters"]:
            path = character["path"]
            for folder in ("custom-thumbnails", "telegram-thumbs"):
                stem = Path(path).stem
                for name in (stem, stem.removeprefix("anime-girls-")):
                    for suffix in (".webp", ".jpg", ".png"):
                        candidate = f"{folder}/{name}{suffix}"
                        if (site / candidate).is_file():
                            page_covers.setdefault(path, href(candidate))
    for group in groups:
        missing = set(group["pages"]) - pages.keys()
        if missing:
            raise ValueError(f'Missing series or movie hubs: {sorted(missing)}')
    sources = {
        path: Cards(path, pages[path]).clips
        for path in {path for group in groups for path in group["pages"]}
    }
    directories = defaultdict(dict)
    extras = defaultdict(dict)
    new_entries = []
    generated = {}
    existing_character_pages = set()
    for group in groups:
        cards = {path: sources[path] for path in group["pages"]}
        for character in group["characters"]:
            path = character["path"]
            clips, matched = matched_clips(character, cards)
            if path not in pages and not clips:
                continue
            if path in pages:
                existing_character_pages.add(path)
                page_clips = Cards(path, pages[path]).clips
                existing = {clip.key for clip in page_clips}
                extras[path].update({clip.key: clip for clip in clips if clip.key not in existing})
            else:
                page_clips = []

            image = tile_image(path, character["name"], [*clips, *page_clips], overrides, page_covers)
            for hub in (set(group["pages"]) if group["name"] == "The Boys" else matched | {group["pages"][0]}):
                if hub != path:
                    directories[hub][path] = (character["name"], image)
            if path in pages:
                continue
            if path in generated:
                raise ValueError(f"Duplicate character path: {path}")
            generated[path] = character_page(character, group, clips)
            new_entries.append({"t": f'{character["name"]} Twixtors � {group["name"]}',
                                "c": group["category"], "u": quote(path), "i": image, "d": []})

    for path, characters in directories.items():
        if len(characters) > 1:
            pages[path] = add_directory(pages[path], characters)
    for path, clips in extras.items():
        if not clips:
            continue
        source = pages[path]
        marker = FOOTER_START.search(source) or HTML_END.search(source)
        if not marker:
            raise ValueError(f"Missing footer or closing body: {path}")
        cards = "\n".join(clip_card(clip) for clip in clips.values())
        block = ('<div class="section-head"><h2>More Twixtors and scenepacks</h2></div>'
                 f'<section class="grid" aria-label="More Twixtors and scenepacks">{cards}</section>\n')
        pages[path] = add_css(source[:marker.start()] + block + source[marker.start():])

    for path in existing_character_pages:
        source, count = re.subn(r"<body(?: data-nt-character-page)?(?=[\s>])", "<body data-nt-character-page", pages[path],
                                count=1, flags=re.I)
        if not count:
            raise ValueError(f"Missing body on character page: {path}")
        pages[path] = add_css(source)

    for path in directories.keys() | extras.keys() | generated.keys() | existing_character_pages:
        target = site / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(generated[path] if path in generated else pages[path], encoding="utf-8")
    missing = static - generated.keys()
    if missing:
        raise ValueError(f"Missing previously published character pages: {sorted(missing)}")
    if 'homelander.html' not in generated or '/homelander.html' not in pages['series-action-theboys.html']:
        raise ValueError("Missing Homelander directory link or page")
    for path, source in generated.items():
        if 'data-nt-character-page' not in source or 'nt-character-clip' not in source:
            raise ValueError(f"Invalid character page: {path}")
    css = (site/'character-pages.css').read_text(encoding='utf-8')
    if 'grid-template-columns: minmax(0,1fr) !important' not in css or re.search(r'--nt-grid-columns:\s*[2-9]', css):
        raise ValueError("Keep the single-column character layout")
    entries.extend(entry for entry in new_entries if entry["u"] not in {e["u"] for e in entries})
    index_path.write_text(script[:index.start(2)] + json.dumps(entries, ensure_ascii=False, separators=(",", ":"))
                          + script[index.end(2):], encoding="utf-8")

    sitemap = site / "sitemap.xml"
    urls = "\n".join(f"  <url><loc>{SITE}{href(path)}</loc></url>" for path in generated)
    original = sitemap.read_text(encoding="utf-8")
    if "</urlset>" not in original:
        raise ValueError("Invalid sitemap")
    sitemap.write_text(original.replace("</urlset>", urls + "\n</urlset>", 1), encoding="utf-8")
    print(f'Created {len(generated)} character pages, reused {len(extras)} existing pages, added character directories to '
          f'{sum(len(items) > 1 for items in directories.values())} hubs.')
    for path, names in directories.items():
        if len(names) > 1:
            print(f"{path}: {', '.join(name for name, _ in names.values())}")


if __name__ == "__main__":
    install(Path(sys.argv[1]), Path(sys.argv[2]))
