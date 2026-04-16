from collections import defaultdict
from typing import Any

from qdrant_client import QdrantClient

from app.tools.github_tool import parse_repo_url
from app.tools.qdrant_tool import search_qdrant, _get_qdrant_client


def _collection_name(repo_url: str) -> str:
    repo_name = parse_repo_url(repo_url).replace("/", "_").replace("-", "_")
    return f"repo_{repo_name}".lower()


def _collection_exists(client: QdrantClient, collection_name: str) -> bool:
    collections = client.get_collections().collections
    return collection_name in {collection.name for collection in collections}


def _scroll_all_points(client: QdrantClient, collection_name: str) -> list[Any]:
    points: list[Any] = []
    offset = None
    while True:
        batch, next_offset = client.scroll(
            collection_name=collection_name,
            limit=256,
            offset=offset,
            with_payload=True,
            with_vectors=False,
        )
        points.extend(batch)
        if next_offset is None:
            break
        offset = next_offset
    return points


def _function_summary(point: Any) -> dict[str, Any]:
    payload = point.payload or {}
    return {
        "name": payload.get("name", ""),
        "content": payload.get("content", ""),
        "file_path": payload.get("file_path", ""),
    }


def _build_function_indexes(points: list[Any]) -> tuple[list[Any], dict[str, list[Any]]]:
    function_points = []
    by_name: dict[str, list[Any]] = defaultdict(list)
    for point in points:
        payload = point.payload or {}
        if payload.get("type") != "function":
            continue
        function_points.append(point)
        name = payload.get("name", "")
        if name:
            by_name[name].append(point)
    return function_points, by_name


def build_call_graph(repo_url: str) -> dict[str, Any]:
    try:
        client = _get_qdrant_client()
        collection_name = _collection_name(repo_url)
        if not _collection_exists(client, collection_name):
            return {"error": f"Collection not found: {collection_name}"}

        points = _scroll_all_points(client, collection_name)
        function_points, by_name = _build_function_indexes(points)

        reverse_graph: dict[str, set[str]] = {str(point.id): set() for point in function_points}
        edges = 0

        for caller in function_points:
            caller_payload = caller.payload or {}
            caller_name = caller_payload.get("name", "")
            calls = caller_payload.get("calls", [])
            if not isinstance(calls, list):
                continue

            for callee_name in calls:
                for target in by_name.get(callee_name, []):
                    reverse_graph[str(target.id)].add(caller_name)
                    edges += 1

        for point in function_points:
            called_by = sorted(reverse_graph.get(str(point.id), set()))
            client.set_payload(
                collection_name=collection_name,
                payload={"called_by": called_by},
                points=[point.id],
            )

        return {"nodes": len(function_points), "edges": edges}
    except Exception as exc:
        return {"error": str(exc)}


def get_neighbors(function_name: str, repo_url: str) -> dict[str, Any]:
    try:
        client = _get_qdrant_client()
        collection_name = _collection_name(repo_url)
        if not _collection_exists(client, collection_name):
            return {"error": f"Collection not found: {collection_name}"}

        points = _scroll_all_points(client, collection_name)
        _, by_name = _build_function_indexes(points)

        matches = by_name.get(function_name, [])
        if not matches:
            return {"error": f"Function not found: {function_name}"}

        focus = matches[0]
        focus_payload = focus.payload or {}
        calls_names = focus_payload.get("calls", [])
        called_by_names = focus_payload.get("called_by", [])

        calls: list[dict[str, Any]] = []
        seen_call_ids: set[str] = set()
        for name in calls_names if isinstance(calls_names, list) else []:
            for point in by_name.get(name, []):
                point_id = str(point.id)
                if point_id in seen_call_ids:
                    continue
                calls.append(_function_summary(point))
                seen_call_ids.add(point_id)

        called_by: list[dict[str, Any]] = []
        seen_called_by_ids: set[str] = set()
        for name in called_by_names if isinstance(called_by_names, list) else []:
            for point in by_name.get(name, []):
                point_id = str(point.id)
                if point_id in seen_called_by_ids:
                    continue
                called_by.append(_function_summary(point))
                seen_called_by_ids.add(point_id)

        return {
            "function": _function_summary(focus),
            "calls": calls,
            "called_by": called_by,
        }
    except Exception as exc:
        return {"error": str(exc)}


def graph_aware_search(
    query: str, repo_url: str, top_k: int = 5
) -> list[dict[str, Any]] | dict[str, str]:
    try:
        semantic_results = search_qdrant(query, repo_url, top_k=top_k)
        if isinstance(semantic_results, dict) and "error" in semantic_results:
            return semantic_results

        # Single scroll — build the function index ONCE instead of per-result
        client = _get_qdrant_client()
        collection_name = _collection_name(repo_url)
        if not _collection_exists(client, collection_name):
            # No graph context available, return semantic results as-is
            return [
                {
                    "content": r.get("content", ""),
                    "file_path": r.get("file_path", ""),
                    "name": r.get("name", ""),
                    "score": r.get("score", 0),
                    "graph_context": {"calls": [], "called_by": []},
                }
                for r in semantic_results
            ]

        points = _scroll_all_points(client, collection_name)
        _, by_name = _build_function_indexes(points)

        enriched: list[dict[str, Any]] = []
        for result in semantic_results:
            func_name = result.get("name", "")
            graph_context: dict[str, Any] = {"calls": [], "called_by": []}

            matches = by_name.get(func_name, [])
            if matches:
                focus = matches[0]
                focus_payload = focus.payload or {}
                calls_names = focus_payload.get("calls", [])
                called_by_names = focus_payload.get("called_by", [])

                calls = []
                seen_ids: set[str] = set()
                for name in (calls_names if isinstance(calls_names, list) else []):
                    for pt in by_name.get(name, []):
                        pid = str(pt.id)
                        if pid not in seen_ids:
                            calls.append(_function_summary(pt))
                            seen_ids.add(pid)

                called_by = []
                seen_cb_ids: set[str] = set()
                for name in (called_by_names if isinstance(called_by_names, list) else []):
                    for pt in by_name.get(name, []):
                        pid = str(pt.id)
                        if pid not in seen_cb_ids:
                            called_by.append(_function_summary(pt))
                            seen_cb_ids.add(pid)

                graph_context = {"calls": calls, "called_by": called_by}

            enriched.append(
                {
                    "content": result.get("content", ""),
                    "file_path": result.get("file_path", ""),
                    "name": result.get("name", ""),
                    "score": result.get("score", 0),
                    "graph_context": graph_context,
                }
            )

        return enriched
    except Exception as exc:
        return {"error": str(exc)}
