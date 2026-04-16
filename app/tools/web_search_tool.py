from typing import Any

from duckduckgo_search import DDGS


def search_web(query: str) -> list[dict[str, Any]]:
    if not query or not query.strip():
        return []

    try:
        with DDGS(timeout=5) as ddgs:
            results = ddgs.text(query, max_results=3)
            output: list[dict[str, Any]] = []
            for item in results:
                output.append(
                    {
                        "title": item.get("title", "") or "",
                        "url": item.get("href", "") or "",
                        "snippet": item.get("body", "") or "",
                    }
                )
            return output[:3]
    except Exception:
        return []
