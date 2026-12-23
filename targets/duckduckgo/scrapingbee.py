"""DuckDuckGo (US) - ScrapingBee HTML API.

Settings: country_code=us render_js=false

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
            "render_js": "false",
        },
    }


if __name__ == "__main__":
    run(
        __file__,
        build_request,
        min_bytes=10_000,
        expect=["result__a", "results_links"],
        blocked_if=["anomaly_modal"],
    )
