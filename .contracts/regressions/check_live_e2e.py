#!/usr/bin/env python3
"""Standing contract: live E2E verification of TrendRadar crawlers & search via local unbrowse-node."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))


def _resolve_token() -> str:
    tok = (os.environ.get("UNBROWSE_AGENT_TOKEN") or "").strip()
    if tok:
        return tok
    node_bin = "/Applications/Unbrowse.app/Contents/MacOS/unbrowse-node"
    if Path(node_bin).is_file():
        out = subprocess.run([node_bin, "agent", "token"], capture_output=True, text=True, timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            return out.stdout.strip()
    return ""


def main() -> int:
    os.environ.setdefault("UNBROWSE_NODE", "http://127.0.0.1:7788")
    tok = _resolve_token()
    if tok:
        os.environ["UNBROWSE_AGENT_TOKEN"] = tok

    import types
    if "trendradar" not in sys.modules:
        for pkg, sub in (
            ("trendradar", REPO / "trendradar"),
            ("trendradar.crawler", REPO / "trendradar" / "crawler"),
            ("trendradar.crawler.search", REPO / "trendradar" / "crawler" / "search"),
            ("trendradar.storage", REPO / "trendradar" / "storage"),
        ):
            m = types.ModuleType(pkg)
            m.__path__ = [str(sub)]  # type: ignore[attr-defined]
            sys.modules[pkg] = m

    from trendradar.crawler.fetcher import DataFetcher
    from trendradar.crawler.search.providers import create_search_provider_from_config, list_providers

    providers = list_providers()
    if providers != ["unbrowse"]:
        print(f"FAIL: expected only ['unbrowse'] provider, got {providers}")
        return 1

    # 1. Live platform feed fetch via DataFetcher (hackernews via Unbrowse hn.algolia.com route)
    fetcher = DataFetcher()
    raw_text, pid, alias = fetcher.fetch_data(("hackernews", "Hacker News"))
    if not raw_text:
        print("FAIL: DataFetcher.fetch_data('hackernews') returned None")
        return 1
    parsed = json.loads(raw_text)
    hn_items = parsed.get("items") or []
    if parsed.get("source") != "unbrowse" or len(hn_items) < 2:
        print(f"FAIL: unexpected DataFetcher payload: {str(parsed)[:300]}")
        return 1

    # 2. Live web search via UnbrowseSearchProvider
    sp = create_search_provider_from_config({})
    hits = sp.search("rust programming language", count=5, topic_id="t1", topic_name="Rust")
    if len(hits) < 2 or hits[0].provider != "unbrowse":
        print(f"FAIL: UnbrowseSearchProvider.search returned too few hits: {hits}")
        return 1

    # 3. Live article page fetch via UnbrowseSearchProvider.fetch_page
    page = sp.fetch_page("https://www.rust-lang.org")
    if "rust" not in page.title.lower() or len(page.content) < 100:
        print(f"FAIL: fetch_page unexpected result: title={page.title!r} len={len(page.content)}")
        return 1

    print(
        f"PASS: TrendRadar live E2E verified "
        f"(providers={providers}, hackernews_items={len(hn_items)}, search_hits={len(hits)}, "
        f"top_url={hits[0].url!r}, page_title={page.title!r}, page_chars={len(page.content)})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
