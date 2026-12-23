"""ChatGPT - ScrapingBee dedicated ChatGPT API.

Input is prompts.txt (one prompt per line)
"""

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parents[2]))
from common import run 


def build_request(prompt):
    
    return {
        "method": "GET",
        "url": "https://app.scrapingbee.com/api/v1/chatgpt",
        "params": {
            "prompt": prompt,
        },
    }


if __name__ == "__main__":
    run(
        __file__,
        build_request,
        min_bytes=200,
        require_json=["results_text"],
        urls_file="prompts.txt",
    )
