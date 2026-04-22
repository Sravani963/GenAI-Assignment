from loguru import logger

from app.config import settings
from app.claims.api.claims_models import PolicyChunk, RAGResult
from app.claims.modules.rag_indexer import COLLECTION_NAME, get_chroma_client, get_embedding_function

DEFAULT_TOP_K = 4


def retrieve_policy(query: str, top_k: int = DEFAULT_TOP_K) -> RAGResult:
    client = get_chroma_client()
    embedding_fn = get_embedding_function()

    try:
        collection = client.get_collection(
            name=COLLECTION_NAME,
            embedding_function=embedding_fn,
        )
    except Exception:
        logger.warning(f"Collection not found: {COLLECTION_NAME}")
        return RAGResult(query=query, chunks=[], combined_context="")

    results = collection.query(query_texts=[query], n_results=min(top_k, collection.count()))

    chunks = []
    documents = results.get("documents", [[]])[0]
    ids = results.get("ids", [[]])[0]
    distances = results.get("distances", [[]])[0]

    for doc, cid, dist in zip(documents, ids, distances):
        score = 1.0 / (1.0 + dist)
        chunks.append(PolicyChunk(
            content=doc,
            source=str(settings.policy_document_path),
            chunk_id=cid,
            relevance_score=round(score, 4),
        ))

    combined = "\n\n---\n\n".join(c.content for c in chunks)
    logger.info(f"Policy retrieved: {len(chunks)} chunks for query: {query[:80]}")
    return RAGResult(query=query, chunks=chunks, combined_context=combined)
