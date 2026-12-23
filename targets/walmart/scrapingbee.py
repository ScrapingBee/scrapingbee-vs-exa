"""Walmart - ScrapingBee dedicated Walmart API.

Pulls the product id out of each URL in urls.txt
"""

import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from common import run  


def build_request(url):

    product_id = re.search(r"/ip/(?:.*?/)?(\d+)", url).group(1)
    return {
        "method": "GET",
        "url": "https://app.scrapingbee.com/api/v1/walmart/product",
        "params": {
            "product_id": product_id,
            "light_request": "true",
            "device": "desktop",
            "domain": "com",
        },
    }


if __name__ == "__main__":
    run(
        __file__,
        build_request,
        min_bytes=1_000,
        require_json=["title", "id"],
    )
