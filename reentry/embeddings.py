from functools import lru_cache

from .config import EMBED_DIM, EMBED_MODEL

# bge models expect this prefix on queries (not on passages). Drop it for other models.
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


@lru_cache(maxsize=1)
def _model():
    from sentence_transformers import SentenceTransformer
    m = SentenceTransformer(EMBED_MODEL)
    if m.get_sentence_embedding_dimension() != EMBED_DIM:
        raise RuntimeError("Model dimension differs from EMBED_DIM in reentry/config.py")
    return m


def embed_passages(texts):
    return _model().encode(texts, normalize_embeddings=True, batch_size=16,
                           show_progress_bar=False)


def embed_query(q: str):
    return _model().encode(QUERY_PREFIX + q, normalize_embeddings=True)