"""Disposable keyless-search worker, with one query on stdin and JSON on stdout."""

import json
import sys


def main():
    from ddgs import DDGS
    from ddgs.exceptions import DDGSException

    query = json.load(sys.stdin)
    if not isinstance(query, str) or not 1 <= len(query) <= 300:
        return 2
    try:
        with DDGS(timeout=5) as search:
            hits = search.text(query, backend="duckduckgo", max_results=5)
    except DDGSException:
        return 1
    json.dump([
        {"title": str(hit.get("title") or "")[:180], "url": str(hit.get("href") or "")[:2048],
         "snippet": str(hit.get("body") or "")[:520]}
        for hit in hits[:5]
    ], sys.stdout)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
