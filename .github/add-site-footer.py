"""Add the shared footer to the generated GitHub Pages site."""
import json
import re
import sys
from collections import defaultdict
from html import escape, unescape
from pathlib import Path
from urllib.parse import quote, unquote, urljoin, urlsplit

GROUPS = {
    "Movies": "movies.html",
    "Anime": "anime.html",
    "Series": "series.html",
    "Sports": "sports.html",
    "Cars": "cars.html",
    "Intro": "intro.html",
    "Raw Clips": "raw-clips.html",
}
NAVIGATION = {
    "Home": "/",
    "Explore & Sort": "/explore.html",
    "Telegram Packs": "/telegram-packs.html",
    "FAQ": "/faq.html",
    "About Us": "/about.html",
}
LEGAL = {
    "Terms of Use": "/terms.html",
    "Privacy Policy": "/privacy.html",
    "DMCA Notice": "/dmca.html",
    "Cookie Policy": "/cookies.html",
    "Contact Us": "/contact.html",
}
SOCIAL = {
    "Instagram: @patel_jayu_45": "https://www.instagram.com/patel_jayu_45/",
    "Instagram: @nitrographyy": "https://www.instagram.com/nitrographyy/",
    "Instagram: @nitro.amv": "https://www.instagram.com/nitro.amv/",
    "YouTube: @nitrographyy": "https://www.youtube.com/@nitrographyy",
    "YouTube: @nitrographytxt": "https://www.youtube.com/@nitrographytxt",
    "YouTube: @nitroislive": "https://www.youtube.com/@nitroislive1",
}
TELEGRAM = "https://t.me/twixtorsbynitro"
ANCHOR = re.compile(r"<a\b([^>]*)>(.*?)</a\s*>", re.I | re.S)
FOOTER = re.compile(r"<footer\b[^>]*>(.*?)</footer\s*>", re.I | re.S)
HEADING = re.compile(r"<h[1-6]\b[^>]*>(.*?)</h[1-6]\s*>", re.I | re.S)
HEAD_END = re.compile(r"</head\s*>", re.I)
BODY_END = re.compile(r"</body\s*>", re.I)
STYLESHEET = '<link rel="stylesheet" href="/site-footer.css">'


def plain_text(value):
    return " ".join(unescape(re.sub(r"<[^>]*>", "", value)).split())


def attribute(attributes, name):
    match = re.search(
        rf"""\s{name}\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s>]+))""",
        attributes,
        re.I,
    )
    return unescape(next(group for group in match.groups() if group is not None)) if match else ""


def page_path(href, origin=""):
    target = urlsplit(urljoin("/" + quote(origin), href))
    if target.netloc and target.netloc.lower() not in {"nitrotwixtor.com", "www.nitrotwixtor.com"}:
        return ""
    if target.scheme not in {"", "http", "https"}:
        return ""
    return unquote(target.path).lstrip("/") or "index.html"


def link(label, href, current):
    if href.startswith("/"):
        active = ' aria-current="page"' if page_path(href) == current else ""
    else:
        active = ' target="_blank" rel="noopener noreferrer"'
    return f'<a href="{escape(href)}"{active}>{escape(label)}</a>'


def link_list(entries, current):
    return "<ul>" + "".join(f"<li>{link(label, href, current)}</li>" for label, href in entries.items()) + "</ul>"


def js_data(path, name):
    script = path.read_text(encoding="utf-8")
    assignment = re.search(rf"\bconst {name}\s*=\s*", script)
    if not assignment:
        raise ValueError(f"Missing {name} in {path}")
    return json.JSONDecoder().raw_decode(script, assignment.end())[0]


def catalog(site, pages):
    collections = js_data(site / "catalog-shelves.js", "collections")
    search_index = js_data(site / "site-search.js", "SITE_INDEX")
    directories = {}
    for label, root in GROUPS.items():
        subpages = {}
        visited = {root}
        pending = [root]
        while pending:
            source = pending.pop()
            for attrs, body in ANCHOR.findall(pages[source]):
                if "category-card" not in attribute(attrs, "class").split():
                    continue
                href = attribute(attrs, "href")
                path = page_path(href, source)
                heading = HEADING.search(body)
                title = plain_text(heading[1] if heading else body)
                if path in pages and title and path not in visited:
                    subpages[path] = title
                    visited.add(path)
                    pending.append(path)

        shelves = {
            item["path"] + ".html": item["title"]
            for item in collections.values()
            if item["group"] == Path(root).stem
        }
        missing = shelves.keys() - pages.keys()
        if missing:
            raise ValueError(f"Missing collection pages: {sorted(missing)}")

        index_pages = {}
        for clip in search_index:
            if clip["c"].partition(" · ")[0] != label:
                continue
            path = page_path(clip["u"])
            if path in pages and path not in visited and path not in shelves:
                heading = HEADING.search(pages[path])
                if heading:
                    index_pages[path] = plain_text(heading[1])

        directories[label] = {
            **shelves,
            **dict(sorted((subpages | index_pages).items(), key=lambda item: item[1].casefold())),
        }
    return directories


def original_links(source, current, directories):
    existing = set(NAVIGATION.values()) | set(LEGAL.values()) | {TELEGRAM} | set(SOCIAL.values())
    existing.update("/" + path for path in GROUPS.values())
    existing.update("/" + path for group in directories.values() for path in group)
    local_links = []
    for anchor in ANCHOR.finditer(source):
        attrs, body = anchor.groups()
        href = attribute(attrs, "href")
        label = plain_text(body)
        if not href or not label:
            continue
        resolved = href if urlsplit(href).netloc or not page_path(href, current) else "/" + page_path(href, current)
        if resolved not in existing or label.casefold().startswith("back ") or "sponsored" in attribute(attrs, "rel").split():
            local_links.append(anchor[0])
    return '<div class="nt-footer-local">' + "\n".join(local_links) + "</div>" if local_links else ""


def render(current, directories, year, old_footer):
    groups = []
    for label, root in GROUPS.items():
        entries = [link(f"All {label}", "/" + quote(root), current)]
        entries.extend(link(title, "/" + quote(path), current) for path, title in directories[label].items())
        items = "".join(f"<li>{entry}</li>" for entry in entries)
        groups.append(f'<details><summary>{escape(label)}</summary><ul>{items}</ul></details>')

    return f'''<footer class="nt-footer">
  <div class="nt-footer-grid">
    <div>
      <h2>NitroTwixtor</h2>
      <p>Premium 4K 60FPS Twixtor clips and scenepacks for video editors across Movies, Anime, Series, Sports, and Cars.</p>
      {link("Telegram (@twixtorsbynitro)", TELEGRAM, current)}
    </div>
    <div>
      <h2>Navigation</h2>
      {link_list(NAVIGATION, current)}
    </div>
    <div>
      <h2>Legal</h2>
      {link_list(LEGAL, current)}
    </div>
    <div>
      <h2>Follow &amp; Subscribe</h2>
      {link_list(SOCIAL, current)}
    </div>
  </div>
  <div class="nt-footer-catalog">
    <h2>Browse the catalog</h2>
    <div class="nt-footer-groups">{"".join(groups)}</div>
  </div>
  {original_links(old_footer, current, directories)}
  <p class="nt-footer-copyright">&copy; {year} NitroTwixtor (Twixtors by Nitro). All rights reserved.</p>
</footer>'''


def install(site):
    pages = {}
    for path in sorted(site.rglob("*.html")):
        source = path.read_bytes().decode("utf-8")
        if HEAD_END.search(source) and BODY_END.search(source):
            pages[path.relative_to(site).as_posix()] = source

    required = {*GROUPS.values(), *(page_path(url) for url in (*NAVIGATION.values(), *LEGAL.values()))}
    if missing := required - pages.keys():
        raise ValueError(f"Missing footer destinations: {sorted(missing)}")

    directories = catalog(site, pages)
    year = (re.search(r"&copy;\s*(\d{4})", pages["index.html"]) or [None, "2026"])[1]
    for path, source in pages.items():
        old = FOOTER.search(source)
        if old and 'class="nt-footer"' in old[0]:
            continue
        footer = render(path, directories, year, old[1] if old else "")
        if old:
            source = source[:old.start()] + footer + source[old.end():]
        else:
            source = BODY_END.sub(lambda match: footer + "\n" + match[0], source, count=1)
        source = HEAD_END.sub(lambda match: STYLESHEET + "\n" + match[0], source, count=1)
        (site / path).write_bytes(source.encode("utf-8"))

    print(f"Shared footer applied to {len(pages)} pages")
    for label, entries in directories.items():
        print(f"{label}: {len(entries)} catalog links plus landing page")


if __name__ == "__main__":
    install(Path(sys.argv[1]))
