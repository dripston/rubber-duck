import os
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from dotenv import load_dotenv
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams
from sentence_transformers import SentenceTransformer

from app.tools.ast_tool import parse_file
from app.tools.github_tool import get_file_structure, parse_repo_url, read_files
from app.utils.chunker import smart_chunk

load_dotenv()

QDRANT_URL = os.getenv("QDRANT_URL")
QDRANT_API_KEY = os.getenv("QDRANT_API_KEY")
EMBEDDING_MODEL_NAME = "all-MiniLM-L6-v2"
EMBEDDING_SIZE = 384

_model: SentenceTransformer | None = None


def _get_model() -> SentenceTransformer:
    global _model
    if _model is None:
        _model = SentenceTransformer(EMBEDDING_MODEL_NAME)
    return _model


_qdrant_client: QdrantClient | None = None


def _get_qdrant_client() -> QdrantClient:
    global _qdrant_client
    if not QDRANT_URL:
        raise ValueError("QDRANT_URL is not set")
    if _qdrant_client is None:
        _qdrant_client = QdrantClient(url=QDRANT_URL, api_key=QDRANT_API_KEY)
    return _qdrant_client


def _collection_name(repo_url: str) -> str:
    repo_name = parse_repo_url(repo_url).replace("/", "_").replace("-", "_")
    return f"repo_{repo_name}".lower()


def _session_collection_name(repo_url: str) -> str:
    repo_name = parse_repo_url(repo_url).replace("/", "_").replace("-", "_")
    return f"sessions_{repo_name}".lower()


def _is_skipped_path(path: str) -> bool:
    lower_path = path.lower()
    file_name = Path(path).name.lower()
    blocked_extensions = {
        ".png",
        ".jpg",
        ".jpeg",
        ".gif",
        ".svg",
        ".webp",
        ".ico",
        ".bmp",
        ".lock",
    }
    blocked_names = {"package-lock.json", "yarn.lock", "pnpm-lock.yaml", ".env"}

    if "node_modules/" in lower_path or "node_modules\\" in lower_path:
        return True
    if ".git/" in lower_path or ".git\\" in lower_path:
        return True
    if file_name in blocked_names:
        return True
    if Path(file_name).suffix in blocked_extensions:
        return True
    return False


def init_collection(repo_url: str) -> dict[str, Any]:
    try:
        client = _get_qdrant_client()
        collection_name = _collection_name(repo_url)
        collections = client.get_collections().collections
        collection_names = {collection.name for collection in collections}
        if collection_name not in collection_names:
            client.create_collection(
                collection_name=collection_name,
                vectors_config=VectorParams(size=EMBEDDING_SIZE, distance=Distance.COSINE),
            )
        return {"status": "ok", "collection": collection_name}
    except Exception as exc:
        return {"error": str(exc)}


def _ensure_session_collection(repo_url: str) -> str:
    client = _get_qdrant_client()
    collection_name = _session_collection_name(repo_url)
    collections = client.get_collections().collections
    collection_names = {collection.name for collection in collections}
    if collection_name not in collection_names:
        client.create_collection(
            collection_name=collection_name,
            vectors_config=VectorParams(size=EMBEDDING_SIZE, distance=Distance.COSINE),
        )
    return collection_name


def embed_and_store(chunks: list[dict[str, Any]], repo_url: str) -> dict[str, Any]:
    try:
        if not chunks:
            return {"status": "ok", "chunks_stored": 0}

        init_result = init_collection(repo_url)
        if "error" in init_result:
            return init_result

        collection_name = _collection_name(repo_url)
        client = _get_qdrant_client()
        model = _get_model()

        contents = [chunk.get("content", "") for chunk in chunks]
        vectors = model.encode(contents).tolist()

        points: list[PointStruct] = []
        for chunk, vector in zip(chunks, vectors):
            points.append(
                PointStruct(
                    id=str(uuid.uuid4()),
                    vector=vector,
                    payload={
                        "content": chunk.get("content", ""),
                        "file_path": chunk.get("file_path", ""),
                        "repo_url": chunk.get("repo_url", repo_url),
                        "type": chunk.get("type", "module"),
                        "name": chunk.get("name", ""),
                        "calls": chunk.get("calls", []),
                        "called_by": chunk.get("called_by", []),
                        "imports": chunk.get("imports", []),
                        "start_line": chunk.get("start_line", 1),
                        "end_line": chunk.get("end_line", 1),
                        "language": chunk.get("language", "unknown"),
                    },
                )
            )

        client.upsert(collection_name=collection_name, points=points)
        return {"status": "ok", "chunks_stored": len(points)}
    except Exception as exc:
        return {"error": str(exc)}


def search_qdrant(query: str, repo_url: str, top_k: int = 5) -> list[dict[str, Any]] | dict[str, str]:
    try:
        client = _get_qdrant_client()
        model = _get_model()
        collection_name = _collection_name(repo_url)
        query_vector = model.encode([query])[0].tolist()

        results = client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=top_k,
            with_payload=True,
        )

        output: list[dict[str, Any]] = []
        for item in results:
            payload = item.payload or {}
            output.append(
                {
                    "content": payload.get("content", ""),
                    "file_path": payload.get("file_path", ""),
                    "name": payload.get("name", ""),
                    "calls": payload.get("calls", []),
                    "called_by": payload.get("called_by", []),
                    "score": item.score,
                }
            )
        return output
    except Exception as exc:
        return {"error": str(exc)}


def store_session(session: dict[str, Any], repo_url: str) -> dict[str, Any]:
    try:
        client = _get_qdrant_client()
        model = _get_model()
        collection_name = _ensure_session_collection(repo_url)
        query_text = session.get("query", "")
        vector = model.encode([query_text])[0].tolist()

        payload = {
            "query": query_text,
            "mode": session.get("mode", ""),
            "files_involved": session.get("files_involved", []),
            "resolution": session.get("resolution", ""),
            "timestamp": session.get("timestamp")
            or datetime.now(timezone.utc).isoformat(),
        }

        client.upsert(
            collection_name=collection_name,
            points=[PointStruct(id=str(uuid.uuid4()), vector=vector, payload=payload)],
        )
        return {"status": "ok"}
    except Exception as exc:
        return {"error": str(exc)}


def recall_session(query: str, repo_url: str, top_k: int = 3) -> list[dict[str, Any]] | dict[str, str]:
    try:
        client = _get_qdrant_client()
        model = _get_model()
        collection_name = _session_collection_name(repo_url)
        query_vector = model.encode([query])[0].tolist()

        results = client.search(
            collection_name=collection_name,
            query_vector=query_vector,
            limit=top_k,
            with_payload=True,
        )

        output: list[dict[str, Any]] = []
        for item in results:
            payload = item.payload or {}
            output.append(
                {
                    "query": payload.get("query", ""),
                    "mode": payload.get("mode", ""),
                    "files_involved": payload.get("files_involved", []),
                    "resolution": payload.get("resolution", ""),
                    "timestamp": payload.get("timestamp", ""),
                    "score": item.score,
                }
            )
        return output
    except Exception as exc:
        return {"error": str(exc)}


async def embed_codebase(repo_url: str) -> dict[str, Any]:
    try:
        structure = await get_file_structure(repo_url)
        if isinstance(structure, dict) and "error" in structure:
            return structure

        file_paths = [
            item["path"]
            for item in structure
            if item.get("type") == "file" and not _is_skipped_path(item.get("path", ""))
        ]

        if not file_paths:
            return {"status": "ok", "chunks_stored": 0}

        file_map = await read_files(repo_url, file_paths)
        if isinstance(file_map, dict) and "error" in file_map:
            return file_map

        all_chunks: list[dict[str, Any]] = []
        for path, content in file_map.items():
            if isinstance(content, str) and content.startswith("Error reading file:"):
                continue
            if not isinstance(content, str):
                continue

            parsed = parse_file(path, content)
            chunks = smart_chunk(parsed, content, path, repo_url)
            all_chunks.extend(chunks)

        return embed_and_store(all_chunks, repo_url)
    except Exception as exc:
        return {"error": str(exc)}
