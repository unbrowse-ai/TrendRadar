#!/usr/bin/env python3
"""Standing contract: TrendRadar must be Unbrowse-only (no DeepSeek search or raw NewsNow scraper)."""

from __future__ import annotations

import py_compile
import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
CRAWLER = REPO / "trendradar" / "crawler"

REQUIRED_FILES = [
    CRAWLER / "unbrowse" / "client.py",
    CRAWLER / "unbrowse" / "__init__.py",
    CRAWLER / "unbrowse_client.py",
    CRAWLER / "search" / "providers" / "unbrowse.py",
]

FORBIDDEN_PATHS = [
    CRAWLER / "search" / "providers" / "deepseek.py",
]

FORBIDDEN_RX = re.compile(
    r"DeepSeekSearchProvider|providers\.deepseek|newsnow\.busiyi\.world|"
    r"\brequests\.get\b|\brequests\.post\b|self\.session\.get\(",
)


def main() -> int:
    errors: list[str] = []
    for req in REQUIRED_FILES:
        if not req.is_file():
            errors.append(f"MISSING required file: {req.relative_to(REPO)}")
    for path in FORBIDDEN_PATHS:
        if path.exists():
            errors.append(f"FORBIDDEN legacy path still exists: {path.relative_to(REPO)}")

    py_files = sorted(CRAWLER.rglob("*.py"))
    for py in py_files:
        rel = py.relative_to(REPO).as_posix()
        if rel.startswith("trendradar/crawler/unbrowse/"):
            continue
        txt = py.read_text(encoding="utf-8", errors="ignore")
        for m in FORBIDDEN_RX.finditer(txt):
            ln = txt.count("\n", 0, m.start()) + 1
            errors.append(f"FORBIDDEN token {m.group(0)!r} in {rel}:{ln}")
        try:
            py_compile.compile(str(py), doraise=True)
        except py_compile.PyCompileError as exc:
            errors.append(f"SYNTAX error in {rel}: {exc}")

    if errors:
        print(f"FAIL: TrendRadar unbrowse-only check found {len(errors)} issue(s):")
        for e in errors[:40]:
            print(f"  - {e}")
        return 1

    print(
        f"PASS: TrendRadar is Unbrowse-only "
        f"(deepseek provider removed, {len(py_files)} crawler Python files compile with zero raw requests.get/newsnow)"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
