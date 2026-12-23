"""Best Buy - ScrapingBee HTML API.

Settings: render_js=false device=mobile country_code=us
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
            "render_js": "false",
            "device": "mobile",
            "country_code": "us",
            "premium_proxy": "true",
        },
    }


if __name__ == "__main__":
    run(
        __file__,
        build_request,
        min_bytes=60_000,
        expect=["sku", "customer-price", "priceView"],
        blocked_if=["are you a robot"],
    )
