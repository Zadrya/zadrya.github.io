#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-3.0-or-later
"""Check the pages of the site: links, languages, privacy and pictures.

`html-validate` checks the HTML itself. This script checks what it cannot know:
every internal link and file exists, nothing is loaded from another host, there
is no script, and each page has its translation with the same structure.
"""

import sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit

ORIGIN = "https://zadrya.github.io"
POLICY = (
    "default-src 'none'; style-src 'self'; img-src 'self'; font-src 'self'; "
    "base-uri 'none'; form-action 'none'"
)
# Links that a visitor may follow. The addresses under Application/releases
# exist once a release has these two files.
HOSTS = {"github.com", "docs.github.com"}
DOWNLOAD = "https://github.com/Zadrya/Application/releases/latest/download/"
DOWNLOADS = {"zadrya.apk", "zadrya.apk.sha256"}
# What GitHub Pages may publish from the top of the repository. It never copies
# files whose name starts with a dot or an underscore.
PUBLIC = {
    "404.html",
    "LICENSE",
    "LICENSES",
    "assets",
    "es",
    "index.html",
    "install",
    "privacy",
    "robots.txt",
    "sitemap.xml",
    "support",
}


class Page(HTMLParser):
    """The elements and ids of one page."""

    def __init__(self, text: str) -> None:
        super().__init__()
        self.elements: list[tuple[str, dict[str, str]]] = []
        self.feed(text)
        self.ids = {a["id"] for _, a in self.elements if "id" in a}

    def handle_starttag(self, tag, attrs):
        self.elements.append((tag, {k: v or "" for k, v in attrs}))

    def outline(self) -> list[str]:
        """The tags in order: a translation has the same ones."""
        return [tag for tag, _ in self.elements]


def address(root: Path, path: Path) -> str:
    """The address at which [path] is served."""
    return "/" + path.relative_to(root).as_posix().removesuffix("index.html")


def check(root: Path) -> list[str]:
    """The problems of the site in [root]."""
    files = [root / "404.html", *sorted(root.glob("**/index.html"))]
    pages = {address(root, f): Page(f.read_text("utf-8")) for f in files}
    problems = []

    def target(url: str) -> str | None:
        parts = urlsplit(url)
        if parts.scheme or parts.netloc or not parts.path.startswith("/"):
            return f"is not an address from the root: {url}"
        if parts.path in pages:
            if parts.fragment and parts.fragment not in pages[parts.path].ids:
                return f"has no such place: {url}"
            return None
        if parts.path.endswith("/") or not (root / parts.path[1:]).is_file():
            return f"does not exist: {url}"
        return None

    for name, page in pages.items():

        def report(text: str, name: str = name) -> None:
            problems.append(f"{name}: {text}")

        tags = page.outline()
        if tags.count("h1") != 1:
            report("needs one h1")
        metas = [a for t, a in page.elements if t == "meta"]
        if not any(
            a.get("http-equiv") == "Content-Security-Policy" and a["content"] == POLICY
            for a in metas
        ):
            report("does not have the content security policy")
        if not any(a.get("name") == "description" and a["content"] for a in metas):
            report("has no description")
        alternates = {}
        for tag, attrs in page.elements:
            if tag in {"script", "iframe", "object", "embed", "form", "video", "audio"}:
                report(f"has a {tag}")
            if "style" in attrs or tag == "style":
                report(f"has a style in {tag}, which the policy blocks")
            if any(key.startswith("on") for key in attrs):
                report(f"has an event handler in {tag}")
            if "srcset" in attrs:
                report("has a srcset, which this script does not read")
            if tag == "img":
                missing = {"src", "alt", "width", "height"} - attrs.keys()
                if missing:
                    report(f"has a picture without {', '.join(sorted(missing))}")
            loaded = [attrs["src"]] if "src" in attrs else []
            if tag == "link":
                href = attrs.get("href", "")
                if attrs.get("rel") == "alternate":
                    alternates[attrs.get("hreflang")] = href
                if attrs.get("rel") in {"alternate", "canonical"}:
                    if not href.startswith(ORIGIN + "/"):
                        report(f"has a wrong {attrs['rel']}: {href}")
                    href = href.removeprefix(ORIGIN)
                loaded.append(href)
                if attrs.get("rel") == "canonical" and href != name:
                    report(f"has another canonical address: {href}")
            if attrs.get("property") == "og:image":
                loaded.append(attrs["content"].removeprefix(ORIGIN))
            for url in loaded:
                if problem := target(url):
                    report(problem)
            if tag == "a":
                href = attrs.get("href", "")
                parts = urlsplit(href)
                if href.startswith("#"):
                    if href[1:] not in page.ids:
                        report(f"has no such place: {href}")
                elif not parts.scheme:
                    if problem := target(href):
                        report(problem)
                elif parts.scheme != "https" or parts.hostname not in HOSTS:
                    report(f"links to an unknown host: {href}")
                elif "/releases/" in href:
                    if href.removeprefix(DOWNLOAD) not in DOWNLOADS:
                        report(f"links to an unknown download: {href}")
        if name == "/404.html":
            continue
        spanish = name.startswith("/es/")
        english = "/" + name.removeprefix("/es/") if spanish else name
        expected = {
            "en": ORIGIN + english,
            "es": ORIGIN + "/es" + english,
            "x-default": ORIGIN + english,
        }
        if alternates != expected:
            report(f"does not name its languages: {alternates}")
        lang = next(a.get("lang") for t, a in page.elements if t == "html")
        if lang != ("es" if spanish else "en"):
            report(f"has the wrong language: {lang}")
        twin = english if spanish else "/es" + name
        if twin not in pages:
            report("has no translation")
        elif pages[twin].outline() != tags:
            report(f"has another structure than {twin}")

    site_map = (root / "sitemap.xml").read_text("utf-8")
    for name in pages.keys() - {"/404.html"}:
        if f"<loc>{ORIGIN}{name}</loc>" not in site_map:
            problems.append(f"sitemap.xml: does not have {name}")
    return problems


def check_published(root: Path) -> list[str]:
    """The files for development that GitHub Pages would publish."""
    problems = []
    if (root / ".nojekyll").exists():
        problems.append(".nojekyll: would publish what _config.yml excludes")
    config = (root / "_config.yml").read_text("utf-8").splitlines()
    excluded = {line[4:].strip() for line in config if line.startswith("  - ")}
    for path in sorted(root.iterdir()):
        name = path.name
        if name[0] not in "._" and name not in PUBLIC | excluded:
            problems.append(f"{name}: would be published: exclude it in _config.yml")
    return problems


def main() -> int:
    """Check the site in the folder given, or in this repository."""
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent.parent
    root = root.resolve()
    problems = check(root) + check_published(root)
    for problem in problems:
        print(f"error: {problem}", file=sys.stderr)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
