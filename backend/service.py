"""API del backend: una sola función, responder(mensaje, historial) -> dict."""
import json
import logging
import threading

from backend import config
from backend.mock import responder_mock
from backend.prompts import SYSTEM_PROMPT, lista_catalogo, mensaje_con_contexto

log = logging.getLogger("cafe")
if not log.handlers:
    _handler = logging.StreamHandler()
    _handler.setFormatter(logging.Formatter("%(asctime)s [cafe] %(message)s", "%H:%M:%S"))
    log.addHandler(_handler)
    log.setLevel(logging.INFO)
    log.propagate = False

MENSAJE_FALLA = "No pude responder ahora, intenta de nuevo en un momento."
MENSAJE_SIN_INDICE = "Todavía no tengo cargados los documentos de la tienda. Hay que correr: python -m backend.ingest"


def _respuesta(answer: str, sources=None, order=None, error=None) -> dict:
    return {"answer": answer, "sources": sources or [], "order": order, "error": error}


def _fuentes(fragmentos: list[dict]) -> list[dict]:
    """Un fragmento por archivo (el más parecido), con un extracto de hasta 200 caracteres."""
    fuentes = {}
    for f in fragmentos:
        fuentes.setdefault(f["doc"], {"doc": f["doc"], "snippet": " ".join(f["text"].split())[:200]})
    return list(fuentes.values())


_carga = threading.Lock()


def _precargar() -> None:
    """Carga las librerías pesadas, el modelo de embeddings y el índice (la primera vez tarda bastante)."""
    with _carga:
        try:
            from backend import llm
            from backend.rag import retrieve

            retrieve("hola")
            llm.cliente().interactions
            log.info("Listo para responder.")
        except Exception as e:  # si falta algo, responder() lo reporta con su propio mensaje
            log.warning("Precarga incompleta: %s", e)


# Se adelanta la carga en segundo plano para que la primera pregunta responda rápido.
if not config.MOCK:
    threading.Thread(target=_precargar, daemon=True).start()


def responder(mensaje: str, historial: list[dict]) -> dict:
    """historial: [{"role": "user" | "assistant", "content": str}, ...] (turnos previos, sin el mensaje actual)."""
    try:
        log.info("Pregunta: %s", mensaje)
        if config.MOCK:
            return responder_mock(mensaje, historial)

        # Se importan aquí para que el modo MOCK no cargue Chroma ni Gemini.
        with _carga:  # espera a que termine la precarga, si sigue en curso
            from backend import llm
            from backend.rag import IndiceNoEncontrado, retrieve

        try:
            fragmentos = retrieve(mensaje)
        except IndiceNoEncontrado as e:
            log.error("%s", e)
            return _respuesta(MENSAJE_SIN_INDICE, error="index_missing")
        log.info("Recuperado: %s", ", ".join(f"{f['doc']} ({f['score']:.2f})" for f in fragmentos))

        catalogo = json.loads(config.CATALOGO_PATH.read_text(encoding="utf-8"))
        sistema = SYSTEM_PROMPT + "\n" + lista_catalogo(catalogo)
        pasos = llm.armar_conversacion(historial, mensaje_con_contexto(mensaje, fragmentos))
        texto, order = llm.generar(sistema, pasos)
        return _respuesta(texto, sources=_fuentes(fragmentos), order=order)
    except Exception as e:  # responder nunca lanza excepciones al front
        log.error("Falló la respuesta: %s", e)
        return _respuesta(MENSAJE_FALLA, error="llm_unavailable")
