"""Google Search - Exa Contents API."""

import sys
from pathlib import Path
from urllib.parse import urlencode

sys.path.append(str(Path(__file__).resolve().parents[2]))
from common import run  


def build_request(query):
  
    serp = "https://www.google.com/search?" + urlencode(
        {"q": query, "gl": "us", "hl": "en"}
    )
    return {
        "method": "POST",
        "url": "https://api.exa.ai/contents",
        "json": {
            "urls": [serp],
            "text": {"includeHtmlTags": True, "maxCharacters": 1_000_000},
            "maxAgeHours": 0,
            "livecrawlTimeout": 15_000,
        },
    }


if __name__ == "__main__":
    run(
        __file__,
        build_request,
        require_json=["text"],
        urls_file="queries.txt",
    )
