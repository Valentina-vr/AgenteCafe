"""API del backend: una sola función, responder(mensaje, historial) -> dict."""
from backend import config
from backend.mock import responder_mock


def _respuesta(answer: str, sources=None, order=None, error=None) -> dict:
    return {"answer": answer, "sources": sources or [], "order": order, "error": error}


def responder(mensaje: str, historial: list[dict]) -> dict:
    """historial: [{"role": "user" | "assistant", "content": str}, ...] (turnos previos, sin el mensaje actual)."""
    if config.MOCK:
        return responder_mock(mensaje, historial)
    return _respuesta("El modo real aún no está implementado.", error="not_implemented")
