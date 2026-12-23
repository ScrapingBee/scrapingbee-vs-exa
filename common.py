"""Shared file for the target scripts: read the URL list, fire the request
at every URL, log what happened.

This file only handles: concurrency, the API key header,
timing, and writing results to disk.

    python targets/zillow/scrapingbee.py                 # all URLs in urls.txt
    python targets/zillow/exa.py --limit 50              # just the first 50
    python targets/zillow/exa.py --concurrency 5
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import re
import statistics
import sys
import time
from datetime import datetime
from pathlib import Path

import httpx
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / ".env")

BLOCK_TITLES = [
    "robot or human",
    "are you a robot",
    "access denied",
    "access to this page has been denied",
    "pardon our interruption",
    "just a moment",
    "attention required",
    "security check",
    "human verification",
    "verify you are a human",
    "request unsuccessful",
    "bot detection",
    "blocked",
    "403 forbidden",
]


BLOCK_BODY = [
    "to discuss automated access",
    "enter the characters you see below",
    "type the characters you see in this image",
    "please enable cookies and reload the page",
    "_incapsula_resource",
    "px-captcha",
    "/captcha-delivery",
    "cf-browser-verification",
    "checking your browser before accessing",
    "our systems have detected unusual traffic",
]

_TITLE_RE = re.compile(r"(?is)<title[^>]*>(.*?)</title>")


def looks_blocked(body: str, extra: tuple = ()) -> str | None:
    """Return the matched signature if this is a challenge page, else None."""
    low = body.lower()
    m = _TITLE_RE.search(body)
    if m:
        title = m.group(1).strip().lower()[:120]
        for t in BLOCK_TITLES:
            if t in title:
                return f"title:{t}"
    for marker in list(extra) + BLOCK_BODY:
        if marker.lower() in low:
            return marker
    return None

_TAGS = re.compile(r"(?s)<[^>]+>")


NO_RETRY = {"http_404", "http_410", "http_451"}


def _load_urls(path: Path, limit: int | None) -> list[str]:

    if not path.exists():
        sys.exit(f"no URL file at {path}")
    out, seen = [], set()
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or line in seen:
            continue
        seen.add(line)
        out.append(line)
        if limit and len(out) >= limit:
            break
    if not out:
        sys.exit(f"{path} is empty — add URLs first")
    return out


def _is_exa(url: str) -> bool:
    return "exa.ai" in url


def _auth(request: dict) -> dict:
    """Attach the right credential for whichever API this request goes to.

    ScrapingBee takes the key in the query string as `api_key`; it also accepts
    an Authorization header, which is what is used here so the key never lands
    in a logged URL. Exa takes `x-api-key` (it accepts a bearer token too, but
    x-api-key is the documented header).
    """
    headers = request.setdefault("headers", {})

    if _is_exa(request["url"]):
        key = os.getenv("EXA_API_KEY", "").strip()
        if not key:
            sys.exit("EXA_API_KEY is not set — copy .env.example to .env and fill it in")
        headers["x-api-key"] = key
        headers.setdefault("Content-Type", "application/json")
        return request

    key = os.getenv("SCRAPINGBEE_API_KEY", "").strip()
    if not key:
        sys.exit("SCRAPINGBEE_API_KEY is not set — copy .env.example to .env and fill it in")
    headers["Authorization"] = f"Bearer {key}"
    return request


def _judge(resp_status, body, error, min_bytes, expect, blocked_if, require_json):

    if error:
        return False, "transport_error"
    # Anything 2xx is a delivered response; whether it is a *useful* one is
    # decided below.
    if not (resp_status and 200 <= resp_status < 300):
        return False, f"http_{resp_status}"

    if require_json:
        try:
            data = json.loads(body)
        except Exception:
            return False, "bad_json"

        if isinstance(data, dict) and isinstance(data.get("results"), list):
            if not data["results"]:
                return False, "empty_results"
            data = data["results"][0]
        elif isinstance(data, list):
            if not data:
                return False, "empty_results"
            data = data[0]
        if not isinstance(data, dict):
            return False, "bad_json"
        missing = [k for k in require_json if not data.get(k)]
        return (False, f"missing_{missing[0]}") if missing else (True, "ok")

    low = body.lower()
    big_enough = len(body) >= min_bytes
    has_content = any(m.lower() in low for m in expect) if expect else True

    if big_enough and has_content:
        return True, "ok"

    if (sig := looks_blocked(body, tuple(blocked_if))):
        return False, "blocked"
    if not big_enough:
        return False, "thin_content"
    return False, "missing_markers"


def _exa_response(resp):

    meta = {}
    text = resp.text

    try:
        data = resp.json()
    except Exception:
        return resp.status_code, text, None, meta

    if not isinstance(data, dict):
        if isinstance(data, list):
            meta["results"] = len(data)
        return resp.status_code, text, None, meta

    if (cost := data.get("costDollars")) and isinstance(cost, dict):
        meta["cost_usd"] = cost.get("total")
    if rid := data.get("requestId"):
        meta["request_id"] = rid

    results = data.get("results")
    if isinstance(results, list):
        meta["results"] = len(results)
        if results and isinstance(results[0], dict):
            meta["result_keys"] = sorted(results[0])[:12]

    for st in data.get("statuses") or []:
        if isinstance(st, dict) and st.get("status") != "success":
            err = st.get("error") or {}
            tag = err.get("tag") if isinstance(err, dict) else str(err)
            meta["exa_error"] = str(tag or st.get("status"))[:120]
            if isinstance(err, dict) and err.get("httpStatusCode"):
                meta["exa_http"] = err["httpStatusCode"]
            break

    if isinstance(data.get("error"), (str, dict)):
        err = data["error"]
        detail = err.get("message") if isinstance(err, dict) else err
        meta["exa_error"] = str(detail)[:300]

    return resp.status_code, text, None, meta


async def _fetch(client, request, timeout):
    """Send one request. Returns (status, latency_ms, body, error, meta)."""
    started = time.perf_counter()
    try:
        resp = await client.request(timeout=timeout, **request)
    except Exception as exc:
        return None, (time.perf_counter() - started) * 1000, "", f"{type(exc).__name__}: {exc}", {}
    latency = (time.perf_counter() - started) * 1000

    if _is_exa(request["url"]):
        status, body, error, meta = _exa_response(resp)
        return status, latency, body, error, meta

    return resp.status_code, latency, resp.text, None, {
        "cost": resp.headers.get("Spb-Cost"),
        "initial_status": resp.headers.get("Spb-Initial-Status-Code"),
    }


def run(
    script,
    build_request,
    *,
    min_bytes=0,
    expect=(),
    blocked_if=(),
    require_json=(),
    urls_file=None,
    samples=10,
    retries=0,
    retry_delay=1.0,
):

    here = Path(script).resolve().parent
    target = here.name
    provider = Path(script).stem

    p = argparse.ArgumentParser(description=f"{target} / {provider}")
    p.add_argument("--limit", type=int, help="only the first N URLs")
    p.add_argument("--concurrency", type=int, help="parallel requests")
    p.add_argument("--urls", help="use a different URL file")
    p.add_argument("--abort-after", type=int, default=100,
                   help="give up if the first N requests all fail (0 = never)")
    p.add_argument("--retries", type=int, default=None,
                   help=f"extra attempts per failed URL (this target's default: {retries})")
    p.add_argument("--retry-delay", type=float, default=None,
                   help=f"seconds to wait before a retry (default: {retry_delay})")
    p.add_argument("--dry-run", action="store_true", help="print the first request, send nothing")
    args = p.parse_args()

    if args.retries is not None:
        retries = max(0, args.retries)
    if args.retry_delay is not None:
        retry_delay = max(0.0, args.retry_delay)

    url_path = Path(args.urls) if args.urls else (Path(urls_file) if urls_file else here / "urls.txt")
    if not url_path.is_absolute():
        url_path = (here / url_path).resolve()
    urls = _load_urls(url_path, args.limit)

    if args.dry_run:
        print(json.dumps(build_request(urls[0]), indent=2, ensure_ascii=False))
        return


    _auth(build_request(urls[0]))

    default_conc = 10 if provider == "scrapingbee" else 5
    env_conc = os.getenv(f"{provider.upper()}_CONCURRENCY", "").strip()
    concurrency = args.concurrency or (int(env_conc) if env_conc else default_conc)

    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    out = ROOT / "results" / f"{target}_{provider}_{stamp}"
    (out / "samples").mkdir(parents=True, exist_ok=True)
    (out / "request.json").write_text(
        json.dumps(build_request(urls[0]), indent=2, ensure_ascii=False)
    )

    retry_note = f", {retries} retry per failure" if retries else ""
    print(f"{target} / {provider}: {len(urls)} URLs, {concurrency} at a time{retry_note} -> {out}")
    asyncio.run(_run_all(
        urls, build_request, concurrency, out, args.abort_after, samples,
        min_bytes, expect, blocked_if, require_json, retries, retry_delay,
    ))


async def _run_all(urls, build_request, concurrency, out, abort_after, samples,
                   min_bytes, expect, blocked_if, require_json, retries=0, retry_delay=1.0):
    results, reasons, saved = [], {}, 0
    sent = 0
    stop = asyncio.Event()
    sem = asyncio.Semaphore(concurrency)
    lock = asyncio.Lock()
    log = (out / "requests.jsonl").open("w", encoding="utf-8")
    t0 = time.perf_counter()

    async def one(i, url, client):
        nonlocal saved, sent
        if stop.is_set():
            return

        tries = []
        for attempt in range(retries + 1):
            if stop.is_set():
                return
            async with sem:
                if stop.is_set():
                    return
                status, latency, body, error, meta = await _fetch(
                    client, _auth(build_request(url)), timeout=320
                )
            async with lock:
                sent += 1

            ok, reason = _judge(status, body, error, min_bytes, expect, blocked_if, require_json)
            tries.append({"status": status, "reason": reason, "latency_ms": round(latency, 1)})

            if ok or reason in NO_RETRY or attempt == retries:
                break
            await asyncio.sleep(retry_delay)


        latency = sum(t["latency_ms"] for t in tries)

        async with lock:
            results.append((ok, latency, len(body), len(tries)))
            if ok:
                if saved < samples:
                    ext = "json" if body.lstrip()[:1] in "{[" else "html"
                    (out / "samples" / f"{i:04d}.{ext}").write_text(body, encoding="utf-8")
                    saved += 1
            else:
                reasons[reason] = reasons.get(reason, 0) + 1

            log.write(json.dumps({
                "i": i,
                "url": url,
                "ok": ok,
                "reason": reason,
                "status": status,
                "latency_ms": round(latency, 1),
                "bytes": len(body),
                "text_chars": len(_TAGS.sub(" ", body)) if body else 0,
                "error": error,
                "meta": meta,
                **({"attempts": tries} if len(tries) > 1 else {}),
            }, ensure_ascii=False) + "\n")
            log.flush()

            done = len(results)
            good = sum(1 for r in results if r[0])
            if done % 25 == 0 or done == len(urls):
                print(f"  {done}/{len(urls)}  success {100 * good / done:.1f}%")
            # Nothing is getting through — don't burn the other 900 requests.
            if abort_after and done >= abort_after and good == 0 and not stop.is_set():
                stop.set()
                print(f"  ABORT: 0 successes in the first {done} requests")

    limits = httpx.Limits(max_connections=concurrency * 2, max_keepalive_connections=concurrency)
    async with httpx.AsyncClient(limits=limits, follow_redirects=True) as client:
        await asyncio.gather(*(one(i, u, client) for i, u in enumerate(urls)))
    log.close()

    _summarise(results, reasons, out, len(urls), time.perf_counter() - t0, stop.is_set(),
               retries, sent)


def _summarise(results, reasons, out, requested, elapsed, aborted, retries=0, sent=None):
    done = len(results)
    good = sum(1 for r in results if r[0])
    lat = sorted(r[1] for r in results)
    sizes = [r[2] for r in results if r[0]]

    def pct(p):
        return round(lat[min(len(lat) - 1, int(p / 100 * (len(lat) - 1)))], 1) if lat else 0

    summary = {
        "requested": requested,
        "completed": done,
        "successes": good,
        "success_rate": round(good / done, 4) if done else 0,
        "aborted": aborted,
        "latency_ms": {
            "mean": round(statistics.fmean(lat), 1) if lat else 0,
            "p50": pct(50), "p90": pct(90), "p95": pct(95), "p99": pct(99),
            "min": round(lat[0], 1) if lat else 0,
            "max": round(lat[-1], 1) if lat else 0,
        },
        "avg_bytes_on_success": int(statistics.fmean(sizes)) if sizes else 0,
        "failures": dict(sorted(reasons.items(), key=lambda kv: -kv[1])),
        "wall_clock_s": round(elapsed, 1),
    }
    if retries:
        retried = sum(1 for r in results if r[3] > 1)
        summary["retry_policy"] = {
            "retries": retries,
            "urls_retried": retried,
            "requests_sent": sent,
            "saved_by_retry": sum(1 for r in results if r[0] and r[3] > 1),
        }

    try:
        out.mkdir(parents=True, exist_ok=True)
        (out / "summary.json").write_text(json.dumps(summary, indent=2))
    except Exception as exc:
        fallback = Path.home() / f"bench-summary-{out.name}.json"
        fallback.write_text(json.dumps(summary, indent=2))
        print(f"\n  !! could not write to {out} ({type(exc).__name__})")
        print(f"  !! summary saved to {fallback} instead")

    print(f"\n  success     {good}/{done}  ({summary['success_rate']:.1%})")
    print(f"  latency     p50 {summary['latency_ms']['p50']:.0f}ms   "
          f"p95 {summary['latency_ms']['p95']:.0f}ms")
    print(f"  avg size    {summary['avg_bytes_on_success'] / 1024:.0f} KB")
    if rp := summary.get("retry_policy"):
        print(f"  retries     {rp['urls_retried']} URLs retried, "
              f"{rp['saved_by_retry']} rescued, {rp['requests_sent']} requests sent")
    if reasons:
        print(f"  failures    {', '.join(f'{k}: {v}' for k, v in summary['failures'].items())}")
    print(f"  saved to    {out}")
