"""Walmart - Exa Contents API."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from common import run  


SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "id": {"type": "string"},
        "price": {"anyOf": [{"type": "number"}, {"type": "null"}]},
    },
    "required": ["title", "id"],
}


def build_request(url):

    return {
        "method": "POST",
        "url": "https://api.exa.ai/contents",
        "json": {
            "urls": [url],
            "maxAgeHours": 0,
            "livecrawlTimeout": 15_000,
            "summary": {"schema": SCHEMA},
        },
    }


if __name__ == "__main__":
    run(
        __file__,
        build_request,
        require_json=["summary"],
    )
