"""Respuestas fijas para MOCK=1: permiten usar el front sin clave ni internet."""
import unicodedata


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return sin_tildes.lower()


def responder_mock(mensaje: str, historial: list[dict]) -> dict:
    m = _normalizar(mensaje)

    if any(p in m for p in ("cuanto", "cotiz", "total", "bolsas")):
        return {
            "answer": "¡Con gusto! 2 bolsas de Café Molido Montaña 500 g con envío a Medellín "
                      "te quedan en $84.000. (Respuesta de prueba, modo MOCK.)",
            "sources": [],
            "order": {
                "city": "Medellín",
                "items": [{"id": "P012", "name": "Café Molido Montaña 500 g", "qty": 2, "price_cop": 38000}],
                "subtotal_cop": 76000,
                "shipping_cop": 8000,
                "total_cop": 84000,
            },
            "error": None,
        }

    if any(p in m for p in ("devol", "garant", "envio", "politica")):
        return {
            "answer": "Puedes devolver productos dentro de los 10 días calendario siguientes a la entrega, "
                      "sin abrir y en su empaque original. (Respuesta de prueba, modo MOCK.)",
            "sources": [
                {"doc": "politicas.md", "snippet": "Aceptamos devoluciones dentro de los 10 días calendario siguientes a la entrega..."},
                {"doc": "faq.md", "snippet": "¿Puedo devolver un café que ya abrí? Por razones de higiene..."},
            ],
            "order": None,
            "error": None,
        }

    if "error" in m or "falla" in m:
        return {
            "answer": "No pude responder ahora, intenta de nuevo en un momento.",
            "sources": [],
            "order": None,
            "error": "llm_unavailable",
        }

    if any(p in m for p in ("futbol", "clima", "receta", "politica nacional")):
        return {
            "answer": "Eso no lo manejo, pero con gusto te ayudo con cafés, accesorios, envíos o devoluciones "
                      "de Café Antioqueño. (Respuesta de prueba, modo MOCK.)",
            "sources": [],
            "order": None,
            "error": None,
        }

    return {
        "answer": "¡Hola! Soy el asistente de Café Antioqueño (modo MOCK). Pregúntame por productos, "
                  "envíos, garantías, devoluciones o pídeme una cotización.",
        "sources": [],
        "order": None,
        "error": None,
    }
