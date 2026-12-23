"""Redfin - ScrapingBee HTML API.

Settings: premium_proxy=true country_code=us render_js=false
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from common import run 


def build_request(url):
  
    return {
        "method": "GET",
        "url": "https://app.scrapingbee.com/api/v1",
        "params": {
            "url": url,
            "country_code": "us",
            "render_js": "true",
            'block_resources': 'false',
        },
    }


if __name__ == "__main__":
    run(
        __file__,
        build_request,
        min_bytes=80_000,
        expect=["__reactServerState", "statsValue", "homeAddress"],
        blocked_if=["press & hold"],
    )
