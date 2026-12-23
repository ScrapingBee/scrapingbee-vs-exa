#!/usr/bin/env python3
"""Run every target script, one after another.

    python run_all.py
    python run_all.py --provider scrapingbee
    python run_all.py --targets zillow,ebay --limit 100

"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
TARGETS = ROOT / "targets"


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--provider",
                   choices=["scrapingbee", "exa", "both"],
                   default="both")
    p.add_argument("--targets", help="comma-separated folder names (default: all)")
    args, passthrough = p.parse_known_args()

    names = (
        [n.strip() for n in args.targets.split(",")]
        if args.targets
        else sorted(d.name for d in TARGETS.iterdir() if d.is_dir())
    )
    providers = (
        ["scrapingbee", "exa"] if args.provider == "both" else [args.provider]
    )

    scripts = [
        TARGETS / name / f"{prov}.py"
        for name in names
        for prov in providers
        if (TARGETS / name / f"{prov}.py").exists()
    ]

    failed = []
    for i, script in enumerate(scripts, 1):
        print(f"\n{'=' * 70}\n[{i}/{len(scripts)}] {script.relative_to(ROOT)}\n{'=' * 70}")
        if subprocess.run([sys.executable, str(script), *passthrough]).returncode:
            failed.append(str(script.relative_to(ROOT)))

    print(f"\n{len(scripts) - len(failed)}/{len(scripts)} scripts finished")
    for f in failed:
        print(f"  failed: {f}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
