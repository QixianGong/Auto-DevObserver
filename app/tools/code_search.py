import logging
import os

import chromadb
from chromadb.config import Settings

logger = logging.getLogger("auto_devobserver.tools.code_search")

CHROMA_DIR = os.getenv("CHROMA_PERSIST_DIR", "./data/chromadb")
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "code_vectors")


def search_code_context(query: str, repo_name: str, top_k: int = 5) -> list[dict]:
    client = chromadb.PersistentClient(
        path=CHROMA_DIR,
        settings=Settings(anonymized_telemetry=False),
    )

    try:
        collection = client.get_collection(COLLECTION_NAME)
    except Exception:
        logger.warning("Vector collection not found")
        return []

    results = collection.query(
        query_texts=[query],
        n_results=top_k,
        where={"repo": repo_name} if repo_name else None,
    )

    context_chunks = []
    if results and results["metadatas"] and results["documents"]:
        for meta, doc, distance in zip(
            results["metadatas"][0],
            results["documents"][0],
            results["distances"][0] if results.get("distances") else [0.0] * len(results["documents"][0]),
        ):
            context_chunks.append({
                "file_path": meta.get("file_path", "unknown"),
                "start_line": meta.get("start_line", 0),
                "end_line": meta.get("end_line", 0),
                "code": doc,
                "relevance_score": round(1 - distance, 4),
            })

    logger.info("Code search returned %d chunks for query: '%s'", len(context_chunks), query[:60])
    return context_chunks
