#!/usr/bin/env python3
"""Collect 1000 URLs per target from the sites whose sitemaps we can fetch
directly (no proxy needed).

    python tools/collect_sitemaps.py             # all of them
    python tools/collect_sitemaps.py zillow bol  # just these

Sampling is spread evenly across each sitemap rather than taking the first
1000 lines — consecutive sitemap entries tend to be the same region, brand or
category, which would make the benchmark easier than real traffic.

Targets whose sitemaps are behind a bot wall (Walmart, Redfin, Allegro,
eBay, Uber Eats, Amazon, Airbnb rooms) are handled by
tools/collect_via_scrapingbee.py instead.
"""

from __future__ import annotations

import gzip
import re
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
TARGETS = ROOT / "targets"
N = 1000

UA = {
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
}
LOC = re.compile(r"<loc>(.*?)</loc>", re.I | re.S)


def fetch(url: str) -> str:
    r = httpx.get(url, headers=UA, timeout=120, follow_redirects=True)
    r.raise_for_status()
    body = r.content
    if body[:2] == b"\x1f\x8b":
        body = gzip.decompress(body)
    return body.decode("utf-8", "ignore")


def locs(url: str) -> list[str]:
    return [u.strip() for u in LOC.findall(fetch(url))]


def spread(items: list[str], n: int) -> list[str]:
    """Take n items spread evenly across the list."""
    if len(items) <= n:
        return items
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


def from_index(index_url: str, keep: str, leaves: int = 6) -> list[str]:
    """Walk a sitemap index: pick `leaves` leaf sitemaps spread across it,
    then sample URLs matching `keep` evenly from each."""
    children = locs(index_url)
    
    xml_children = [u for u in children if u.endswith((".xml", ".xml.gz"))]
    picked = spread(xml_children or children, leaves)
    if not picked:
        raise RuntimeError(f"no child sitemaps found in {index_url}")
    per_leaf = -(-N // len(picked))  # ceil
    out: list[str] = []
    for leaf in picked:
        try:
            found = [u for u in locs(leaf) if re.search(keep, u)]
        except Exception as exc:
            print(f"    skipped {leaf}: {type(exc).__name__}")
            continue
        print(f"    {len(found):>6} from {leaf.rsplit('/', 1)[-1]}")
        out += spread(found, per_leaf)
    return out


# --- per-target collectors --------------------------------------------------

def zillow() -> list[str]:
    return from_index(
        "https://www.zillow.com/xml/indexes/us/hdp/for-sale-by-agent.xml.gz",
        r"/homedetails/.*_zpid",
    )


def emag() -> list[str]:
    return from_index(
        "https://www.emag.ro/sitemaps/offers-available-index.xml",
        r"/pd/[A-Z0-9]+",
    )


def bol() -> list[str]:
    return from_index(
        "https://www.bol.com/sitemap/nl-nl/",
        r"/nl/nl/p/.*/\d+/",
    )


def workday() -> list[str]:
    """Editorial article pages: all customer stories, topped up with
    perspectives (same page shape, both are long-form content pages)."""
    all_urls = locs("https://www.workday.com/en-us/sitemap.xml")
    stories = [u for u in all_urls if "/en-us/customer-stories/" in u]
    persp = [u for u in all_urls if "/en-us/perspectives/" in u]
    print(f"    {len(stories)} customer stories, {len(persp)} perspectives")
    return stories + spread(persp, N - len(stories))


def bestbuy() -> list[str]:
    """The BSIN sitemap lists review pages; strip back to the product page,
    which is the /product/<slug>/<BSIN> form the benchmark targets."""
    urls = from_index("https://sitemaps.bestbuy.com/sitemaps_bsin.xml", r"/product/.+/[A-Z0-9]{10}")
    out, seen = [], set()
    for u in urls:
        m = re.match(r"(https://www\.bestbuy\.com/product/[^/]+/[A-Z0-9]{10})", u)
        if m and m.group(1) not in seen:
            seen.add(m.group(1))
            out.append(m.group(1))
    return out


COLLECTORS = {
    "zillow": zillow,
    "emag": emag,
    "bol": bol,
    "workday": workday,
    "bestbuy": bestbuy,
}


def write(target: str, urls: list[str], source: str) -> None:
    seen, unique = set(), []
    for u in urls:
        if u not in seen:
            seen.add(u)
            unique.append(u)
    unique = unique[:N]
    path = TARGETS / target / "urls.txt"
    path.write_text(
        f"# {target}: {len(unique)} URLs\n# source: {source}\n\n" + "\n".join(unique) + "\n"
    )
    flag = "" if len(unique) == N else f"  (short of {N})"
    print(f"  -> {len(unique)} URLs written to {path.relative_to(ROOT)}{flag}")


SOURCES = {
    "zillow": "sitemap index /xml/indexes/us/hdp/for-sale-by-agent.xml.gz",
    "emag": "sitemap index /sitemaps/offers-available-index.xml",
    "bol": "sitemap index /sitemap/nl-nl/",
    "workday": "sitemap /en-us/sitemap.xml (customer-stories + perspectives)",
    "bestbuy": "sitemaps.bestbuy.com/sitemaps_bsin.xml (review URLs trimmed to the product page)",
}


def main(argv: list[str]) -> int:
    names = argv or list(COLLECTORS)
    for name in names:
        if name not in COLLECTORS:
            print(f"no sitemap collector for {name!r}; try collect_via_scrapingbee.py")
            continue
        print(f"\n{name}:")
        try:
            write(name, COLLECTORS[name](), SOURCES[name])
        except Exception as exc:
            print(f"  FAILED: {type(exc).__name__}: {exc}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
