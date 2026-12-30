#!/usr/bin/env python3
"""Rules for the Centi site. Run from the repository root: python3 tools/check.py"""
import json
import re
import sys
from html.parser import HTMLParser
from pathlib import Path

PUBLIC = Path(__file__).resolve().parent.parent / "public"
PAGES = [
    "index.html", "en/index.html",
    "privacidade/index.html", "en/privacy/index.html",
    "eliminar-conta/index.html", "en/delete-account/index.html",
    "termos/index.html", "en/terms/index.html",
    "join/index.html",
]
REQUIRED = PAGES + ["404.html", "style.css", "favicon.svg", "_headers", "_redirects", ".well-known/assetlinks.json"]
ALLOWED_EXTERNAL_LINKS = {
    "https://www.cnpd.pt",
    "https://www.awin.com/privacy",
    "https://play.google.com/store/apps/details?id=com.pinussoftware.centi",
}  # clickable only; nothing is loaded from outside
CONTACT = "pinusoftware@gmail.com"
FORBIDDEN_TAGS = {"script", "iframe", "form", "object", "embed", "style", "base"}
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
        self.problems: list[str] = []  # inline styles, event handlers, preconnect

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        self.tags.add(tag)
        if tag == "html":
            self.lang = a.get("lang")
        if tag == "title":
            self.title = True
        for name, _ in attrs:
            if name == "style":
                self.problems.append(f"<{tag}> has a style attribute (the CSP blocks inline styles)")
            elif name.startswith("on"):
                self.problems.append(f"<{tag}> has an event handler {name} (the CSP blocks it)")
        if tag == "link" and "preconnect" in (a.get("rel") or "").lower():
            self.problems.append("<link rel=preconnect> is not allowed")
        for key in ("href", "src", "action"):
            if a.get(key):
                self.refs.append((tag, a[key]))


def check_assetlinks() -> None:
    """A broken file only shows on phones, where invite links quietly stop opening the app."""
    try:
        target = json.loads((PUBLIC / ".well-known/assetlinks.json").read_text())[0]["target"]
        assert target["package_name"] == "com.pinussoftware.centi"
        shas = target["sha256_cert_fingerprints"]
        assert shas and all(re.fullmatch(r"([0-9A-F]{2}:){31}[0-9A-F]{2}", s) for s in shas)
    except (OSError, ValueError, KeyError, IndexError, AssertionError):
        err("public/.well-known/assetlinks.json is missing or wrong")


def parse(html: str) -> Page:
    p = Page()
    p.feed(html)
    p.close()
    return p


def audit(p: Page) -> list[str]:
    """Rules that apply to one page's markup, independent of files on disk."""
    out = [f"<{t}> is not allowed" for t in sorted(p.tags & FORBIDDEN_TAGS)]
    out += p.problems
    if not p.title:
        out.append("no <title>")
    return out


def violations(html: str) -> list[str]:
    return audit(parse(html))


def resolve(page: Path, url: str) -> Path:
    path = url.split("#")[0].split("?")[0]
    target = PUBLIC / path.lstrip("/") if path.startswith("/") else page.parent / path
    return target / "index.html" if target.is_dir() or path.endswith("/") else target


def inside_public(target: Path) -> bool:
    try:
        target.resolve().relative_to(PUBLIC.resolve())
        return True
    except ValueError:
        return False


def main() -> int:
    check_assetlinks()
    for rel in REQUIRED:
        if not (PUBLIC / rel).is_file():
            err(f"missing public/{rel}")

    for rel in PAGES + ["404.html"]:
        f = PUBLIC / rel
        if not f.is_file():
            continue
        text = f.read_text(encoding="utf-8")
        p = parse(text)
        expected = "en" if rel.startswith("en/") else "pt"
        if rel != "404.html" and p.lang != expected:
            err(f"{rel}: <html lang> is {p.lang!r}, expected {expected!r}")
        for v in audit(p):
            err(f"{rel}: {v}")
        for tag, url in p.refs:
            if url.startswith("mailto:") or url.startswith("#"):
                continue
            if re.match(r"https?://", url):
                if tag == "a" and url.rstrip("/") in ALLOWED_EXTERNAL_LINKS:
                    continue
                err(f"{rel}: external reference {url} ({tag})")
                continue
            target = resolve(f, url)
            if not inside_public(target):
                err(f"{rel}: link escapes public/ {url}")
                continue
            if not target.is_file():
                err(f"{rel}: broken link {url}")
        if rel in PAGES[2:] and CONTACT not in text:
            err(f"{rel}: contact address {CONTACT} missing")

    css = PUBLIC / "style.css"
    if css.is_file() and re.search(r"url\(\s*['\"]?https?:|@import", css.read_text(encoding="utf-8")):
        err("style.css loads something from outside")

    redirects = PUBLIC / "_redirects"
    if redirects.is_file():
        lines = []
        for n, raw in enumerate(redirects.read_text().splitlines(), 1):
            if not raw.strip() or raw.startswith("#"):
                continue
            parts = raw.split()
            if len(parts) < 3:
                err(f"_redirects line {n}: needs 'from to 302'")
                continue
            if parts[2] != "302":
                err(f"_redirects line {n}: status must be 302, got {parts[2]!r}")
            lines.append(parts)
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
        return 1
    print(f"ok: {len(PAGES)} pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
