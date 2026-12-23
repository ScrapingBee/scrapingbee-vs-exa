"""Gemini - ScrapingBee dedicated Gemini API.

Reads chatgpt/prompts.txt so both AI endpoints answer the same prompts.
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from common import run  


def build_request(prompt):
    
    return {
        "method": "GET",
        "url": "https://app.scrapingbee.com/api/v1/gemini",
        "params": {
            "prompt": prompt,
            "country_code": "us",
        },
    }


if __name__ == "__main__":
    run(
        __file__,
        build_request,
        min_bytes=200,
        require_json=["results_text"],
        urls_file="../chatgpt/prompts.txt",
    )
