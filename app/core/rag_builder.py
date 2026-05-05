import ast
import logging
import os
from pathlib import Path

import chromadb
from chromadb.config import Settings

logger = logging.getLogger("auto_devobserver.rag")

CHROMA_DIR = os.getenv("CHROMA_PERSIST_DIR", "./data/chromadb")
COLLECTION_NAME = os.getenv("CHROMA_COLLECTION_NAME", "code_vectors")


def _get_chroma_client() -> chromadb.ClientAPI:
    return chromadb.PersistentClient(
        path=CHROMA_DIR,
        settings=Settings(anonymized_telemetry=False),
    )


def _get_or_create_collection(client: chromadb.ClientAPI):
    return client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )


def extract_ast_chunks(source_code: str, file_path: str) -> list[dict]:
    chunks = []
    try:
        tree = ast.parse(source_code)
    except SyntaxError:
        logger.debug("SyntaxError parsing %s, falling back to line-based chunking", file_path)
        lines = source_code.split("\n")
        for i in range(0, len(lines), 50):
            chunk_lines = lines[i : i + 50]
            chunks.append({
                "file_path": file_path,
                "start_line": i + 1,
                "end_line": i + len(chunk_lines),
                "code": "\n".join(chunk_lines),
                "chunk_type": "fallback_block",
                "name": f"block_{i // 50}",
            })
        return chunks

    for node in ast.iter_child_nodes(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            start = node.lineno
            end = getattr(node, "end_lineno", start + 50)
            code_slice = "\n".join(source_code.split("\n")[start - 1 : end])
            chunks.append({
                "file_path": file_path,
                "start_line": start,
                "end_line": end,
                "code": code_slice,
                "chunk_type": "function" if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) else "class",
                "name": node.name,
            })

    if not chunks:
        lines = source_code.split("\n")
        chunks.append({
            "file_path": file_path,
            "start_line": 1,
            "end_line": len(lines),
            "code": source_code,
            "chunk_type": "module",
            "name": file_path,
        })

    return chunks


def build_vector_store(repo_local_path: str, repo_name: str) -> int:
    logger.info("Building AST vector store for repo: %s", repo_name)
    client = _get_chroma_client()
    try:
        client.delete_collection(COLLECTION_NAME)
    except Exception:
        pass
    collection = _get_or_create_collection(client)

    all_chunks = []
    py_files = list(Path(repo_local_path).rglob("*.py"))
    logger.info("Found %d Python files to index", len(py_files))

    for py_file in py_files:
        rel_path = str(py_file.relative_to(repo_local_path))
        try:
            source = py_file.read_text(encoding="utf-8")
            chunks = extract_ast_chunks(source, rel_path)
            all_chunks.extend(chunks)
        except Exception:
            logger.warning("Failed to process file: %s", rel_path)

    if not all_chunks:
        logger.warning("No chunks extracted from repo")
        return 0

    ids = [f"{repo_name}:{c['file_path']}:{c['start_line']}" for c in all_chunks]
    documents = [c["code"] for c in all_chunks]
    metadatas = [
        {
            "file_path": c["file_path"],
            "start_line": c["start_line"],
            "end_line": c["end_line"],
            "chunk_type": c["chunk_type"],
            "name": c["name"],
            "repo": repo_name,
        }
        for c in all_chunks
    ]

    batch_size = 100
    for i in range(0, len(ids), batch_size):
        collection.add(
            ids=ids[i : i + batch_size],
            documents=documents[i : i + batch_size],
            metadatas=metadatas[i : i + batch_size],
        )

    logger.info("Vector store built: %d chunks indexed for %s", len(all_chunks), repo_name)
    return len(all_chunks)


def retrieve_relevant_code(repo_name: str, query: str, top_k: int = 5) -> list[dict]:
    client = _get_chroma_client()
    try:
        collection = client.get_collection(COLLECTION_NAME)
    except Exception:
        logger.warning("Collection '%s' not found, returning empty results", COLLECTION_NAME)
        return []

    results = collection.query(
        query_texts=[query],
        n_results=top_k,
        where={"repo": repo_name},
    )

    chunks = []
    if results and results["metadatas"] and results["documents"]:
        for meta, doc in zip(results["metadatas"][0], results["documents"][0]):
            chunks.append({
                "file_path": meta.get("file_path", "unknown"),
                "start_line": meta.get("start_line", 0),
                "end_line": meta.get("end_line", 0),
                "code": doc,
                "chunk_type": meta.get("chunk_type", "unknown"),
                "name": meta.get("name", ""),
            })

    return chunks


if __name__ == "__main__":
    import argparse
    from dotenv import load_dotenv

    load_dotenv()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(message)s")
    parser = argparse.ArgumentParser(description="Build AST vector store for a repository")
    parser.add_argument("--repo", required=True, help="Repository full name (e.g., owner/repo)")
    parser.add_argument("--path", required=True, help="Local path to cloned repository")
    args = parser.parse_args()
    count = build_vector_store(args.path, args.repo)
    print(f"Done. Indexed {count} code chunks.")
