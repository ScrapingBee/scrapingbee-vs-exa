"""Airbnb - ScrapingBee HTML API.

Settings: country_code=us render_js=false
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from common import run  


def build_request(url):
    """Exactly the call that was verified by hand, with the URL swapped in."""
    return {
        "method": "GET",
        "url": "https://app.scrapingbee.com/api/v1",
        "params": {
            "url": url,
            "country_code": "us",
            "render_js": "false",
        },
    }


if __name__ == "__main__":
    run(
        __file__,
        build_request,
        min_bytes=100_000,
        expect=["data-deferred-state", "niobe_minimalist"],
        blocked_if=["let's get you back on track"],
    )
