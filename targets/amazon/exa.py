"""Amazon - Exa Contents API."""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from common import run  


SCHEMA = {
    "$schema": "https://json-schema.org/draft/2020-12/schema",
    "type": "object",
    "properties": {
        "title": {"type": "string"},
        "asin": {"type": "string"},
        "price": {"anyOf": [{"type": "number"}, {"type": "null"}]},
    },
    "required": ["title", "asin"],
}


def build_request(url):
    """ScrapingBee has a dedicated Amazon product endpoint returning parsed JSON.

    Exa has no product API. summary.schema is the closest equivalent: an LLM
    extraction over the fetched page, returned as JSON. It costs the same
    $1/1k pages as text, but it is an extraction rather than a parser, so
    treat the field-level agreement between the two providers as a separate
    question from the success rate.
    """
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
