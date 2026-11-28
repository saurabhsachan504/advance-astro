from uuid import NAMESPACE_URL, uuid4, uuid5
from typing import Any, Iterable
import httpx
from fastapi import HTTPException
from .config import Settings

COLLECTION = "astro_knowledge"

def is_configured(settings: Settings) -> bool:
    """Whether the optional local embedding service is ready for retrieval."""
    return bool(settings.embedding_base_url and settings.embedding_model)

async def _embed(text: str, settings: Settings) -> list[float]:
    if not is_configured(settings):
        raise HTTPException(status_code=503, detail="Local embedding service is not configured")
    headers = {"Content-Type": "application/json"}
    if settings.embedding_api_key: headers["Authorization"] = f"Bearer {settings.embedding_api_key}"
    try:
        async with httpx.AsyncClient(timeout=40) as client:
            response = await client.post(f"{settings.embedding_base_url.rstrip('/')}/embeddings", headers=headers, json={"model": settings.embedding_model, "input": text})
            response.raise_for_status(); return response.json()["data"][0]["embedding"]
    except (httpx.HTTPError, KeyError, IndexError) as exc:
        raise HTTPException(status_code=502, detail="Local embedding service did not return an embedding") from exc


async def _embed_many(texts: list[str], settings: Settings) -> list[list[float]]:
    if not is_configured(settings):
        raise HTTPException(status_code=503, detail="Local embedding service is not configured")
    headers = {"Content-Type": "application/json"}
    if settings.embedding_api_key:
        headers["Authorization"] = f"Bearer {settings.embedding_api_key}"
    try:
        async with httpx.AsyncClient(timeout=60) as client:
            response = await client.post(
                f"{settings.embedding_base_url.rstrip('/')}/embeddings",
                headers=headers,
                json={"model": settings.embedding_model, "input": texts},
            )
            response.raise_for_status()
            values = response.json()["data"]
            vectors = [item["embedding"] for item in sorted(values, key=lambda item: item.get("index", 0))]
            if len(vectors) != len(texts):
                raise ValueError("Embedding response length did not match the submitted knowledge records")
            return vectors
    except (httpx.HTTPError, KeyError, IndexError, TypeError, ValueError) as exc:
        raise HTTPException(status_code=502, detail="Local embedding service did not return usable knowledge embeddings") from exc

async def _ensure_collection(vector_size: int, settings: Settings) -> None:
    async with httpx.AsyncClient(timeout=20) as client:
        response = await client.get(f"{settings.qdrant_url.rstrip('/')}/collections/{COLLECTION}")
        if response.status_code == 404:
            created = await client.put(f"{settings.qdrant_url.rstrip('/')}/collections/{COLLECTION}", json={"vectors": {"size": vector_size, "distance": "Cosine"}})
            created.raise_for_status()
        elif response.is_error: response.raise_for_status()

async def ingest_chunk(
    text: str,
    source: str,
    section: str | None,
    settings: Settings,
    *,
    topic: str | None = None,
    language: str = "bilingual",
    source_url: str | None = None,
    editorial_status: str = "approved",
) -> str:
    vector = await _embed(text, settings); await _ensure_collection(len(vector), settings); point_id = str(uuid4())
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.put(f"{settings.qdrant_url.rstrip('/')}/collections/{COLLECTION}/points", json={"points": [{"id": point_id, "vector": vector, "payload": {"text": text, "source": source, "section": section or "", "topic": topic or "", "language": language, "source_url": source_url or "", "editorial_status": editorial_status}}]})
        response.raise_for_status()
    return point_id


async def ingest_curated_records(records: Iterable[dict[str, Any]], settings: Settings, namespace: str) -> list[str]:
    """Idempotently upsert approved, locally-authored knowledge records in one embedding batch."""
    items = list(records)
    if not items:
        return []
    texts = [str(item["text"]) for item in items]
    vectors = await _embed_many(texts, settings)
    await _ensure_collection(len(vectors[0]), settings)
    points = []
    ids = []
    for item, vector in zip(items, vectors, strict=True):
        record_key = str(item["key"])
        point_id = str(uuid5(NAMESPACE_URL, f"veda-astro:{namespace}:{record_key}"))
        ids.append(point_id)
        points.append({
            "id": point_id,
            "vector": vector,
            "payload": {
                "text": str(item["text"]),
                "source": str(item["source"]),
                "section": str(item.get("section") or ""),
                "topic": str(item.get("topic") or ""),
                "language": str(item.get("language") or "bilingual"),
                "source_url": str(item.get("source_url") or ""),
                "editorial_status": "approved",
                "record_key": record_key,
                "namespace": namespace,
            },
        })
    async with httpx.AsyncClient(timeout=60) as client:
        response = await client.put(f"{settings.qdrant_url.rstrip('/')}/collections/{COLLECTION}/points", json={"points": points})
        response.raise_for_status()
    return ids

async def retrieve(
    query: str,
    limit: int,
    settings: Settings,
    *,
    minimum_score: float | None = None,
) -> list[dict]:
    """Return approved knowledge passages above the requested relevance score."""
    vector = await _embed(query, settings)
    async with httpx.AsyncClient(timeout=30) as client:
        response = await client.post(f"{settings.qdrant_url.rstrip('/')}/collections/{COLLECTION}/points/search", json={"vector": vector, "limit": limit, "with_payload": True})
        if response.status_code == 404: return []
        response.raise_for_status()
    return [
        {
            "score": item["score"],
            "text": item["payload"].get("text"),
            "source": item["payload"].get("source"),
            "section": item["payload"].get("section"),
            "topic": item["payload"].get("topic"),
            "language": item["payload"].get("language"),
            "source_url": item["payload"].get("source_url"),
        }
        for item in response.json()["result"]
        if item["score"] >= (settings.knowledge_min_score if minimum_score is None else minimum_score)
    ]
