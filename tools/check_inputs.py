#!/usr/bin/env python3
"""Sanity-check every target's input list before a run.

    python tools/check_inputs.py

Checks the count, duplicates, host consistency, path variety, and — for the
dedicated Amazon/Walmart endpoints — that the id can actually be pulled out of
every URL the script will be handed.
"""

from __future__ import annotations

import re
import sys
from collections import Counter
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parent.parent
TARGETS = ROOT / "targets"
N = 1000

# Targets whose script derives an id from the URL, and the pattern it uses.
ID_PATTERNS = {
    "amazon": (r"/(?:dp|gp/product)/([A-Z0-9]{10})", "amazon/urls.txt"),
    "walmart": (r"/ip/(?:.*?/)?(\d+)", "walmart/urls.txt"),
}

# Targets that read another target's list.
SHARED = {"gemini": "chatgpt/prompts.txt"}


def read(path: Path) -> list[str]:
    if not path.exists():
        return []
    return [
        ln.strip()
        for ln in path.read_text().splitlines()
        if ln.strip() and not ln.lstrip().startswith("#")
    ]


def input_path(target: str) -> Path:
    if target in ID_PATTERNS:
        return TARGETS / ID_PATTERNS[target][1]
    if target in SHARED:
        return TARGETS / SHARED[target]
    for name in ("urls.txt", "queries.txt", "prompts.txt"):
        p = TARGETS / target / name
        if p.exists():
            return p
    return TARGETS / target / "urls.txt"


def main() -> int:
    problems = 0
    targets = sorted(d.name for d in TARGETS.iterdir() if d.is_dir())
    print(f"{'target':<15} {'count':>6}  {'file':<28} notes")
    print("-" * 95)

    for target in targets:
        path = input_path(target)
        lines = read(path)
        unique = list(dict.fromkeys(lines))
        notes = []

        if len(unique) < N:
            notes.append(f"only {len(unique)}/{N}")
        if len(lines) != len(unique):
            notes.append(f"{len(lines) - len(unique)} duplicates")

        if unique and unique[0].startswith("http"):
            hosts = Counter(urlparse(u).netloc.lower() for u in unique)
            if len(hosts) > 1:
                notes.append("hosts: " + ",".join(f"{h}({n})" for h, n in hosts.most_common(3)))
          
            distinct = len({(urlparse(u).path, urlparse(u).query) for u in unique})
            if distinct < len(unique) * 0.9:
                notes.append(f"only {distinct} distinct pages")

        if target in ID_PATTERNS:
            pattern = ID_PATTERNS[target][0]
            missing = [u for u in unique if not re.search(pattern, u)]
            if missing:
                notes.append(f"{len(missing)} URLs with no extractable id, e.g. {missing[0][:50]}")
            else:
                notes.append("id extraction ok on all URLs")

        rel = str(path.relative_to(TARGETS))
        flag = " " if not notes or notes == ["id extraction ok on all URLs"] else "!"
        print(f"{flag}{target:<14} {len(unique):>6}  {rel:<28} {'; '.join(notes)}")
        if flag == "!":
            problems += 1

    print(f"\n{len(targets) - problems}/{len(targets)} targets ready")
    return 1 if problems else 0


if __name__ == "__main__":
    raise SystemExit(main())
