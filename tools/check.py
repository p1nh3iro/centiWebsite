#!/usr/bin/env python3
"""Rules for the Centi site. Run from the repository root: python3 tools/check.py"""
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

PUBLIC = Path(__file__).resolve().parent.parent / "public"
PAGES = [
    "index.html", "en/index.html",
    "privacidade/index.html", "en/privacy/index.html",
    "eliminar-conta/index.html", "en/delete-account/index.html",
]
REQUIRED = PAGES + ["404.html", "style.css", "favicon.svg", "_headers", "_redirects"]
ALLOWED_EXTERNAL_LINKS = {"https://www.cnpd.pt"}  # clickable only; nothing is loaded from outside
CONTACT = "pinusoftware@gmail.com"
errors: list[str] = []


def err(msg: str) -> None:
    errors.append(msg)


class Page(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.lang = None
        self.title = False
        self.refs: list[tuple[str, str]] = []  # (tag, url)
        self.tags: set[str] = set()

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.add(tag)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self.title = True
        for key in ("href", "src", "action"):
            if a.get(key):
                self.refs.append((tag, a[key]))


def resolve(page: Path, url: str) -> Path:
    path = url.split("#")[0].split("?")[0]
    target = PUBLIC / path.lstrip("/") if path.startswith("/") else page.parent / path
    return target / "index.html" if target.is_dir() or path.endswith("/") else target


for rel in REQUIRED:
    if not (PUBLIC / rel).is_file():
        err(f"missing public/{rel}")

for rel in PAGES + ["404.html"]:
    f = PUBLIC / rel
    if not f.is_file():
        continue
    text = f.read_text(encoding="utf-8")
    p = Page()
    p.feed(text)
    expected = "en" if rel.startswith("en/") else "pt"
    if rel != "404.html" and p.lang != expected:
        err(f"{rel}: <html lang> is {p.lang!r}, expected {expected!r}")
    if "<title>" not in text:
        err(f"{rel}: no <title>")
    for forbidden in ("script", "iframe", "form", "link rel=\"preconnect\""):
        if f"<{forbidden}" in text:
            err(f"{rel}: <{forbidden}> is not allowed")
    for tag, url in p.refs:
        if url.startswith("mailto:") or url.startswith("#"):
            continue
        if re.match(r"https?://", url):
            if tag == "a" and url.rstrip("/") in ALLOWED_EXTERNAL_LINKS:
                continue
            err(f"{rel}: external reference {url} ({tag})")
            continue
        if not resolve(f, url).is_file():
            err(f"{rel}: broken link {url}")
    if rel in PAGES[2:] and CONTACT not in text:
        err(f"{rel}: contact address {CONTACT} missing")

css = PUBLIC / "style.css"
if css.is_file() and re.search(r"url\(\s*['\"]?https?:|@import", css.read_text(encoding="utf-8")):
    err("style.css loads something from outside")

redirects = PUBLIC / "_redirects"
if redirects.is_file():
    lines = [l.split() for l in redirects.read_text().splitlines() if l.strip() and not l.startswith("#")]
    want = {("/privacy", "/en/privacy/"), ("/delete-account", "/en/delete-account/")}
    got = {(l[0], l[1]) for l in lines}
    if want - got:
        err(f"_redirects lacks {sorted(want - got)}")
    for _, dest, *_ in lines:
        if not (PUBLIC / dest.lstrip("/") / "index.html").is_file():
            err(f"_redirects target {dest} is not a page")

headers = PUBLIC / "_headers"
if headers.is_file():
    h = headers.read_text()
    for need in ("Content-Security-Policy", "default-src 'none'", "X-Content-Type-Options", "Referrer-Policy"):
        if need not in h:
            err(f"_headers lacks {need}")

if errors:
    print("\n".join(errors))
    sys.exit(1)
print(f"ok: {len(PAGES)} pages")
