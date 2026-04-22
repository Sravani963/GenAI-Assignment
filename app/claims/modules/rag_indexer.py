import hashlib
import re
from pathlib import Path

import chromadb
from chromadb.utils.embedding_functions import OpenAIEmbeddingFunction
from loguru import logger

from app.config import settings

COLLECTION_NAME = "voltedge_policies"


def load_document(path) -> str:
    file_path = Path(path)
    if not file_path.exists():
        raise FileNotFoundError(f"Policy document not found: {file_path}")
    return file_path.read_text(encoding="utf-8")


def split_into_chunks(text: str, chunk_size: int, overlap: int) -> list[str]:
    sections = re.split(r"\n(?=## )", text)
    chunks = []
    for section in sections:
        section = section.strip()
        if not section:
            continue
        if len(section) <= chunk_size:
            chunks.append(section)
        else:
            start = 0
            while start < len(section):
                end = start + chunk_size
                chunks.append(section[start:end].strip())
                start = end - overlap
    return chunks


def chunk_id(content: str) -> str:
    return hashlib.sha256(content.encode("utf-8")).hexdigest()[:16]


def get_chroma_client():
    persist_dir = Path(settings.chroma_persist_dir)
    persist_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(persist_dir))


def get_embedding_function():
    return OpenAIEmbeddingFunction(
        api_key=settings.openai_api_key,
        model_name=settings.openai_embedding_model,
    )


def index_policy_document(force: bool = False) -> int:
    client = get_chroma_client()
    embedding_fn = get_embedding_function()
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        embedding_function=embedding_fn,
    )

    if collection.count() > 0 and not force:
        logger.info(f"Policy already indexed: {collection.count()} chunks")
        return collection.count()

    raw_text = load_document(settings.policy_document_path)
    chunks = split_into_chunks(raw_text, settings.chunk_size, settings.chunk_overlap)
    ids = [chunk_id(c) for c in chunks]
    metadatas = [{"source": str(settings.policy_document_path), "index": i} for i, _ in enumerate(chunks)]

    collection.upsert(ids=ids, documents=chunks, metadatas=metadatas)
    logger.info(f"Policy indexed: {len(chunks)} chunks")
    return len(chunks)
