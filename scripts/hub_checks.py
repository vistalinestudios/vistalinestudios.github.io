#!/usr/bin/env python3
"""Hub checks for Vista Line Studios SEO hub (vistalinestudios.github.io).

Regenerates sitemap.xml from the HTML pages, lints each page for the
required SEO tags (canonical, OG, title, meta description), and checks
internal links + image references. Fails loud (exit 1) on any problem.

Run locally:  python3 scripts/hub_checks.py [--write-sitemap]
In CI the workflow runs it with --write-sitemap and commits the result.
"""
import argparse
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
BASE = "https://vistalinestudios.github.io"
REQUIRED_META = ["canonical", "og:title", "og:description", "og:image"]


def pages():
    return sorted(p for p in ROOT.glob("*.html") if p.name != "404.html" and not p.name.startswith("preview-"))


def build_sitemap():
    urls = [BASE + "/"] + [f"{BASE}/{p.name}" for p in pages()
                           if p.name != "index.html"]
    lines = ['<?xml version="1.0" encoding="UTF-8"?>',
             '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for u in urls:
        lines.append("  <url>")
        lines.append(f"    <loc>{u}</loc>")
        lines.append("  </url>")
    lines.append("</urlset>")
    return "\n".join(lines) + "\n"


def lint_page(path):
    """Return a list of problems for one HTML page."""
    problems = []
    html = path.read_text(encoding="utf-8")
    low = html.lower()
    if "<title>" not in low or "</title>" not in low:
        problems.append("missing <title>")
    if 'name="description"' not in low:
        problems.append("missing meta description")
    for tag in REQUIRED_META:
        if tag == "canonical":
            if 'rel="canonical"' not in low:
                problems.append("missing canonical link")
        elif f'property="{tag}"' not in low:
            problems.append(f"missing {tag}")
    # Answer capsule: a direct answer below the H1 (hub convention).
    if "answer" not in low and "answer-capsule" not in low:
        problems.append("no answer capsule marker (check the H1 answer)")
    return problems


def check_links(path):
    """Return a list of broken internal href/src references."""
    problems = []
    html = path.read_text(encoding="utf-8")
    refs = re.findall(r'(?:href|src)="([^"]+)"', html)
    for ref in refs:
        if ref.startswith(("http://", "https://", "mailto:", "#", "tel:")):
            continue
        if ref.startswith("?"):
            continue
        target = ref.split("#")[0].split("?")[0]
        if not target:
            continue
        if not (ROOT / target).exists():
            problems.append(f"broken internal ref: {ref}")
    return problems


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--write-sitemap", action="store_true")
    args = ap.parse_args()

    errors = []

    # 1. Sitemap
    sitemap = build_sitemap()
    sitemap_path = ROOT / "sitemap.xml"
    if args.write_sitemap:
        sitemap_path.write_text(sitemap, encoding="utf-8")
        print(f"sitemap.xml written ({sitemap.count('<loc>')} urls)")
    elif sitemap_path.exists():
        if sitemap_path.read_text(encoding="utf-8") != sitemap:
            errors.append("sitemap.xml is out of date (run with --write-sitemap)")
    else:
        errors.append("sitemap.xml missing")

    # 2. SEO lint + link check per page
    for page in pages():
        for problem in lint_page(page):
            errors.append(f"{page.name}: {problem}")
        for problem in check_links(page):
            errors.append(f"{page.name}: {problem}")

    # 3. robots.txt + llms.txt must exist
    for needed in ("robots.txt", "llms.txt"):
        if not (ROOT / needed).exists():
            errors.append(f"{needed} missing")

    if errors:
        print(f"FAIL: {len(errors)} problem(s)")
        for e in errors:
            print(f"  - {e}")
        return 1
    print(f"OK: {len(pages())} pages, sitemap + SEO tags + links clean")
    return 0


if __name__ == "__main__":
    sys.exit(main())
