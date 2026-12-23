#!/usr/bin/env python3
"""Collect 1000 URLs per target for the sites whose sitemaps or listing pages
are behind a bot wall, by routing the collection through ScrapingBee.

    python tools/collect_via_scrapingbee.py              # all of them
    python tools/collect_via_scrapingbee.py walmart ebay # just these

This spends ScrapingBee credits — the cost per target is printed as it runs.
The scrape settings used here are for *collecting URLs* and have nothing to do
with the settings the benchmark itself runs; those live in the target scripts.
"""

from __future__ import annotations

import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import quote_plus, unquote

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
TARGETS = ROOT / "targets"
load_dotenv(ROOT / ".env")

N = 1000
KEY = os.getenv("SCRAPINGBEE_API_KEY", "").strip()
WORKERS = 5

_credits = 0


def sb(url: str, tries: int = 3, **params) -> str:
    """One ScrapingBee fetch, retried a few times. Returns '' on failure rather
    than raising, so a single bad page doesn't abandon a whole collection run.

    Retrying is fine here — this is URL collection, not the benchmark. The
    benchmark itself never retries.
    """
    global _credits
    for attempt in range(tries):
        try:
            r = httpx.get(
                "https://app.scrapingbee.com/api/v1",
                params={"url": url, "render_js": "false", **params},
                headers={"Authorization": f"Bearer {KEY}"},
                timeout=240,
            )
        except Exception as exc:
            print(f"    {type(exc).__name__} on {url[:70]}")
            continue
        try:
            _credits += int(r.headers.get("Spb-Cost") or 0)
        except ValueError:
            pass
        if r.status_code == 200:
            return r.text
        if attempt == tries - 1:
            print(f"    [{r.status_code}] {url[:70]}")
    return ""


def sb_many(urls: list[str], **params) -> list[str]:
    with ThreadPoolExecutor(WORKERS) as ex:
        return list(ex.map(lambda u: sb(u, **params), urls))


def spread(items: list[str], n: int) -> list[str]:
    if len(items) <= n:
        return items
    step = len(items) / n
    return [items[int(i * step)] for i in range(n)]


def dedupe(items):
    seen, out = set(), []
    for i in items:
        if i not in seen:
            seen.add(i)
            out.append(i)
    return out


# --- collectors -------------------------------------------------------------

def walmart() -> list[str]:
    """Walmart's item-page sitemaps: an index pointing at a few big leaves."""
    index = sb("https://www.walmart.com/sitemap_hi_ip.xml", premium_proxy="true", country_code="us")
    leaves = re.findall(r"<loc>(.*?)</loc>", index)
    print(f"    {len(leaves)} leaf sitemaps")
    out = []
    per_leaf = -(-N // max(len(leaves), 1))
    for body in sb_many(leaves, premium_proxy="true", country_code="us"):
        found = [u for u in re.findall(r"<loc>(.*?)</loc>", body) if "/ip/" in u]
        print(f"    {len(found)} product URLs")
        out += spread(found, per_leaf)
    return out


REDFIN_SEED = "https://www.redfin.com/city/30749/OH/Columbus"
HOME_RE = re.compile(r'"(/[A-Z]{2}/[^"\']{3,80}/home/\d+)"')
CITY_RE = re.compile(r'"(/city/\d+/[A-Z]{2}/[A-Za-z\-\.%]+)"')


def redfin() -> list[str]:
    """Redfin's sitemaps refuse every proxy tier, so walk city pages instead:
    start from one city, harvest the city links it exposes, then collect the
    home URLs from each."""
    first = sb(REDFIN_SEED, premium_proxy="true", country_code="us")
    cities = dedupe("https://www.redfin.com" + c for c in CITY_RE.findall(first))
    print(f"    {len(cities)} city pages discovered")
    homes = dedupe("https://www.redfin.com" + h for h in HOME_RE.findall(first))

    pages = [f"{c}/page-{n}" for c in cities for n in range(1, 4)]
    for i in range(0, len(pages), 30):
        if len(homes) >= N:
            break
        for body in sb_many(pages[i:i + 30], premium_proxy="true", country_code="us"):
            homes = dedupe(homes + ["https://www.redfin.com" + h for h in HOME_RE.findall(body)])
        print(f"    {len(homes)} home URLs so far")
    return homes


ALLEGRO_TERMS = [
    "laptop", "telefon", "smartfon", "tablet", "monitor", "klawiatura", "myszka",
    "sluchawki", "glosnik", "telewizor", "konsola", "aparat", "obiektyw", "drukarka",
    "dysk ssd", "karta graficzna", "procesor", "pamiec ram", "router", "powerbank",
    "buty", "kurtka", "plecak", "zegarek", "okulary", "torebka", "spodnie", "sukienka",
    "rower", "hulajnoga", "namiot", "spiwor", "kijki", "pilka", "hantle", "mata",
    "ekspres do kawy", "czajnik", "mikrofalowka", "odkurzacz", "pralka", "lodowka",
    "patelnia", "garnek", "blender", "toster", "frytkownica", "zmywarka",
    "wiertarka", "szlifierka", "pilarka", "kosiarka", "myjka cisnieniowa",
    "farba", "panele", "lampa", "fotel", "biurko", "materac", "poduszka", "dywan",
    "zabawka", "klocki", "lalka", "puzzle", "gra planszowa", "hulajnoga dziecieca",
    "wozek", "fotelik samochodowy", "pieluchy", "butelka", "smoczek",
    "opony", "akumulator", "olej silnikowy", "wycieraczki", "bagaznik",
    "karma dla psa", "karma dla kota", "akwarium", "klatka", "obroza",
    "perfumy", "krem", "szampon", "maszynka", "trymer", "suszarka", "prostownica",
    "ksiazka", "sluchawki bezprzewodowe", "smartwatch", "kamera", "projektor",
    "mikrofon", "gitara", "keyboard", "pianino", "skrzypce",
]


def allegro() -> list[str]:
    """Allegro's own listing pages refuse the proxy (every tier returned 500
    during collection), so offer URLs are harvested from search results
    instead. The benchmark still hits allegro.pl directly — this only affects
    where the URL list comes from."""
    # Two query shapes per term: roughly doubles the pool, since each
    # DuckDuckGo page only yields 15-20 distinct offers.
    queries = [f"site:allegro.pl/oferta {t}" for t in ALLEGRO_TERMS]
    queries += [f"site:allegro.pl/oferta {t} nowy" for t in ALLEGRO_TERMS]
    offers: list[str] = []
    for i in range(0, len(queries), 15):
        if len(offers) >= N:
            break
        pages = [
            f"https://html.duckduckgo.com/html/?kl=pl-pl&q={quote_plus(q)}"
            for q in queries[i:i + 15]
        ]
        for body in sb_many(pages, country_code="pl"):
            found = [unquote(u) for u in re.findall(r"uddg=([^&\"]+)", body)]
            # archiwum.allegro.pl serves ended auctions — a different page
            # type, so keep only live offers on the main host.
            offers = dedupe(
                offers + [u for u in found if u.startswith("https://allegro.pl/oferta/")]
            )
        print(f"    {len(offers)} offer URLs so far")
    return offers


EBAY_KEYWORDS = [
    "laptop", "iphone", "sneakers", "watch", "camera", "guitar", "lego",
    "coffee maker", "monitor", "headphones", "bicycle", "drone", "tablet",
    "vacuum", "jacket", "handbag", "keyboard", "speaker", "printer", "tv",
    "backpack", "sunglasses", "power tools", "fishing rod", "board game",
    "vinyl record", "comic book", "sewing machine", "telescope", "skateboard",
    "golf clubs", "car parts", "phone case", "smart watch", "air fryer",
    "microphone", "projector", "router", "hard drive", "graphics card",
]


def ebay() -> list[str]:
    """eBay publishes no usable sitemap, so collect item ids off search pages."""
    pages = [
        f"https://www.ebay.com/sch/i.html?_nkw={quote_plus(k)}&_pgn={n}"
        for k in EBAY_KEYWORDS for n in (1, 2, 3, 4)
    ]
    items: list[str] = []
    for i in range(0, len(pages), 15):
        if len(items) >= N:
            break
        for body in sb_many(pages[i:i + 15], premium_proxy="true", country_code="us"):
            ids = re.findall(r"/itm/(\d{10,14})", body)
            items = dedupe(items + [f"https://www.ebay.com/itm/{x}" for x in ids])
        print(f"    {len(items)} item URLs so far")
    return items


STORE_RE = re.compile(r'(/store/[a-z0-9\-%\.]+/[A-Za-z0-9_\-]{22})')
UE_CITY_RE = re.compile(r'"(/city/[a-z0-9\-/]+)"')
UE_NEAR_RE = re.compile(r'"(/near-me/[a-z0-9\-]+)"')


def ubereats() -> list[str]:
    """/near-me lists stores and links out to city and cuisine pages."""
    first = sb("https://www.ubereats.com/near-me", country_code="us")
    stores = dedupe("https://www.ubereats.com" + s for s in STORE_RE.findall(first))
    more = dedupe(
        ["https://www.ubereats.com" + c for c in UE_CITY_RE.findall(first)]
        + ["https://www.ubereats.com" + c for c in UE_NEAR_RE.findall(first)]
    )
    print(f"    {len(stores)} stores from /near-me, {len(more)} more pages to crawl")

    for i in range(0, len(more), 15):
        if len(stores) >= N:
            break
        for body in sb_many(more[i:i + 15], country_code="us"):
            stores = dedupe(stores + ["https://www.ubereats.com" + s for s in STORE_RE.findall(body)])
            more2 = ["https://www.ubereats.com" + c for c in UE_CITY_RE.findall(body)]
            for m in more2:
                if m not in more:
                    more.append(m)
        print(f"    {len(stores)} store URLs so far")
    return stores


AMAZON_KEYWORDS = [
    "laptop", "headphones", "coffee maker", "running shoes", "backpack",
    "monitor", "keyboard", "blender", "air fryer", "desk lamp",
    "office chair", "water bottle", "yoga mat", "dog food", "phone case",
    "smart watch", "tool set", "bed sheets", "cookware set", "vacuum cleaner",
]


def amazon() -> list[str]:
    """Search result pages; ASINs come straight out of the /dp/ links."""
    pages = [
        f"https://www.amazon.com/s?k={quote_plus(k)}&page={n}"
        for k in AMAZON_KEYWORDS for n in (1, 2, 3)
    ]
    asins: list[str] = []
    for i in range(0, len(pages), 15):
        if len(asins) >= N:
            break
        for body in sb_many(pages[i:i + 15], country_code="us"):
            found = re.findall(r"/dp/([A-Z0-9]{10})", body)
            asins = dedupe(asins + [f"https://www.amazon.com/dp/{a}" for a in found])
        print(f"    {len(asins)} product URLs so far")
    return asins


AIRBNB_CITIES = [
    "New-York--NY", "Los-Angeles--CA", "Chicago--IL", "Miami--FL", "Austin--TX",
    "Seattle--WA", "Denver--CO", "Boston--MA", "Nashville--TN", "San-Diego--CA",
    "Portland--OR", "Las-Vegas--NV", "New-Orleans--LA", "Savannah--GA",
    "Asheville--NC", "Phoenix--AZ", "Orlando--FL", "Charleston--SC",
    "Palm-Springs--CA", "Honolulu--HI",
]


def airbnb() -> list[str]:
    """Airbnb's sitemaps expose landing pages, not rooms. Search pages carry
    the listing ids in their embedded state, 20 per page."""
    pages = [
        f"https://www.airbnb.com/s/{city}/homes?items_offset={off}"
        for city in AIRBNB_CITIES for off in (0, 20, 40, 60)
    ]
    rooms: list[str] = []
    for i in range(0, len(pages), 15):
        if len(rooms) >= N:
            break
        for body in sb_many(pages[i:i + 15], country_code="us"):
            ids = re.findall(r'"listingId":"?(\d+)', body)
            rooms = dedupe(rooms + [f"https://www.airbnb.com/rooms/{x}" for x in ids])
        print(f"    {len(rooms)} room URLs so far")
    return rooms


COLLECTORS = {
    "walmart": walmart,
    "redfin": redfin,
    "allegro": allegro,
    "ebay": ebay,
    "ubereats": ubereats,
    "amazon": amazon,
    "airbnb": airbnb,
}

SOURCES = {
    "walmart": "sitemap_hi_ip_*.xml via ScrapingBee (premium, us)",
    "redfin": "city pages crawled via ScrapingBee (premium, us)",
    "allegro": "offer URLs harvested from DuckDuckGo results via ScrapingBee (pl)",
    "ebay": "search result pages via ScrapingBee (premium, us)",
    "ubereats": "/near-me plus city and cuisine pages via ScrapingBee (us)",
    "amazon": "search result pages via ScrapingBee (us)",
    "airbnb": "search pages via ScrapingBee (us); listing ids from embedded state",
}


def write(target: str, urls: list[str], source: str) -> None:
    unique = dedupe(urls)[:N]
    path = TARGETS / target / "urls.txt"
    path.write_text(
        f"# {target}: {len(unique)} URLs\n# source: {source}\n\n" + "\n".join(unique) + "\n"
    )
    flag = "" if len(unique) == N else f"  (short of {N})"
    print(f"  -> {len(unique)} URLs written to {path.relative_to(ROOT)}{flag}")


def main(argv: list[str]) -> int:
    if not KEY:
        sys.exit("SCRAPINGBEE_API_KEY is not set")
    names = argv or list(COLLECTORS)
    for name in names:
        if name not in COLLECTORS:
            print(f"no collector for {name!r}")
            continue
        before = _credits
        print(f"\n{name}:")
        try:
            write(name, COLLECTORS[name](), SOURCES[name])
        except Exception as exc:
            print(f"  FAILED: {type(exc).__name__}: {exc}")
        print(f"  credits spent on {name}: {_credits - before}")
    print(f"\ntotal ScrapingBee credits spent collecting: {_credits}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
