"""Construye el índice vectorial. Uso: python -m backend.ingest (borra y reconstruye la colección)."""
import re

from backend import config
from backend.rag import embeber

MAX_CHARS = 800
SOLAPE = 80


def documentos() -> list:
    """Archivos a indexar. El catálogo y las tarifas no se indexan: los usa la herramienta."""
    return [config.DATA_DIR / "politicas.md", config.DATA_DIR / "faq.md", *sorted(config.PRODUCTOS_DIR.glob("*.md"))]


def partir_largo(texto: str) -> list[str]:
    """Parte un texto de más de MAX_CHARS en trozos con solapamiento, cortando en espacios."""
    if len(texto) <= MAX_CHARS:
        return [texto]
    trozos, inicio = [], 0
    while inicio < len(texto):
        fin = min(inicio + MAX_CHARS, len(texto))
        if fin < len(texto):
            espacio = texto.rfind(" ", inicio + MAX_CHARS // 2, fin)
            fin = espacio if espacio != -1 else fin
        trozos.append(texto[inicio:fin].strip())
        if fin >= len(texto):
            break
        espacio = texto.find(" ", fin - SOLAPE, fin)  # el solapamiento empieza en una palabra completa
        inicio = espacio + 1 if espacio != -1 else fin - SOLAPE
    return trozos


def fragmentar(texto: str) -> list[str]:
    """Parte por encabezados ## y ### (en la FAQ queda una pregunta por fragmento).
    Cada fragmento lleva el título del documento (# ...) para no perder de qué producto o archivo habla."""
    m = re.search(r"^# (.+)$", texto, flags=re.M)
    titulo = m.group(1).strip() if m else ""
    secciones = re.split(r"^(?=#{2,3} )", texto, flags=re.M)
    fragmentos = []
    for seccion in secciones:
        cuerpo = re.sub(r"^(id: .*|# .*)$", "", seccion, flags=re.M).strip()
        if len(re.sub(r"^#+ .*$", "", cuerpo, flags=re.M).strip()) < 20:  # solo título o vacío
            continue
        encabezado = cuerpo.splitlines()[0] if cuerpo.startswith("##") else ""
        for i, trozo in enumerate(partir_largo(cuerpo)):
            if i > 0 and encabezado:  # las continuaciones también dicen de qué sección son
                trozo = f"{encabezado} (continuación)\n{trozo}"
            fragmentos.append(f"{titulo}\n{trozo}" if titulo else trozo)
    return fragmentos


def main() -> None:
    import chromadb

    textos, metas = [], []
    archivos = documentos()
    for ruta in archivos:
        nombre = ruta.relative_to(config.DATA_DIR).as_posix()  # "politicas.md", "productos/p012.md"
        for frag in fragmentar(ruta.read_text(encoding="utf-8")):
            textos.append(frag)
            metas.append({"doc": nombre})

    print(f"Calculando embeddings con {config.EMBED_MODEL}...")
    vectores = embeber(textos)

    cliente = chromadb.PersistentClient(path=str(config.CHROMA_DIR))
    try:
        cliente.delete_collection(config.COLLECTION_NAME)
    except Exception:
        pass  # no existía
    coleccion = cliente.create_collection(config.COLLECTION_NAME, metadata={"hnsw:space": "cosine"})
    coleccion.add(ids=[f"frag-{i:04d}" for i in range(len(textos))], documents=textos, embeddings=vectores, metadatas=metas)

    print(f"Listo: {len(archivos)} documentos y {len(textos)} fragmentos indexados en {config.CHROMA_DIR}")


if __name__ == "__main__":
    main()
