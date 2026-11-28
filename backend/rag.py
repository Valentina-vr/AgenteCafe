"""Recuperación: retrieve(query, k) -> [{"doc", "text", "score"}] ordenado por similitud."""
from functools import lru_cache

from backend import config


class IndiceNoEncontrado(RuntimeError):
    pass


@lru_cache(maxsize=1)
def modelo_embeddings():
    from sentence_transformers import SentenceTransformer

    try:
        return SentenceTransformer(config.EMBED_MODEL, local_files_only=True)  # ya descargado: no usa internet
    except Exception:
        return SentenceTransformer(config.EMBED_MODEL)  # primera vez: lo descarga


def embeber(textos: list[str]) -> list[list[float]]:
    return modelo_embeddings().encode(textos, normalize_embeddings=True).tolist()


@lru_cache(maxsize=1)
def _coleccion():
    import chromadb

    mensaje = "No encuentro el índice de documentos. Corre primero: python -m backend.ingest"
    if not config.CHROMA_DIR.exists():
        raise IndiceNoEncontrado(mensaje)
    cliente = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    try:
        coleccion = cliente.get_collection(config.COLLECTION_NAME)
    except Exception as e:
        raise IndiceNoEncontrado(mensaje) from e
    if coleccion.count() == 0:
        raise IndiceNoEncontrado(mensaje)
    return coleccion


def retrieve(query: str, k: int = config.TOP_K) -> list[dict]:
    coleccion = _coleccion()
    res = coleccion.query(query_embeddings=embeber([query]), n_results=k)
    fragmentos = [
        {"doc": meta["doc"], "text": texto, "score": round(1 - dist, 4)}  # distancia coseno -> similitud
        for texto, meta, dist in zip(res["documents"][0], res["metadatas"][0], res["distances"][0])
    ]
    return sorted(fragmentos, key=lambda f: f["score"], reverse=True)


if __name__ == "__main__":
    import sys

    pregunta = " ".join(sys.argv[1:]) or "¿Cuánto tiempo tengo para devolver un producto?"
    print(f"Consulta: {pregunta}\n")
    for f in retrieve(pregunta):
        print(f"[{f['score']:.3f}] {f['doc']}: {f['text'][:150]!r}")
