"""Amazon - ScrapingBee dedicated Amazon API.

Pulls the ASIN out of each URL in urls.txt
"""

import re
import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from common import run  


def build_request(url):
    
    asin = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})", url).group(1)
    return {
        "method": "GET",
        "url": "https://app.scrapingbee.com/api/v1/amazon/product",
        "params": {
            "query": asin,
            "light_request": "true",
            "domain": "com",
            "device": "desktop",
        },
    }


if __name__ == "__main__":
    run(
        __file__,
        build_request,
        min_bytes=1_000,
        require_json=["title", "asin"],
    )
