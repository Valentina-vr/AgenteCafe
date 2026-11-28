"""Cliente de Gemini (SDK google-genai, Interactions API) con reintentos."""
import logging
import time
from functools import lru_cache

from google import genai
from google.genai import types

from backend import config

log = logging.getLogger("cafe")

ESPERAS = (2, 4)  # segundos: hasta 2 reintentos con espera creciente
CODIGOS_REINTENTABLES = {429, 503}
TIMEOUT_MS = 20_000
MAX_TURNOS = 6


class LLMNoDisponible(RuntimeError):
    pass


def codigo_de_error(e: Exception):
    """Código HTTP del error (el SDK usa .status_code o .code según la API)."""
    return getattr(e, "status_code", None) or getattr(e, "code", None)


@lru_cache(maxsize=1)
def cliente() -> genai.Client:
    if not config.GEMINI_API_KEY or not config.GEMINI_MODEL:
        raise LLMNoDisponible("Faltan GEMINI_API_KEY o GEMINI_MODEL en el archivo .env")
    opciones = types.HttpOptions(
        timeout=TIMEOUT_MS,
        retry_options=types.HttpRetryOptions(attempts=1),  # los reintentos los manejamos aquí
    )
    return genai.Client(api_key=config.GEMINI_API_KEY, http_options=opciones)


def crear_interaccion(**kwargs):
    """Llama a Gemini. Reintenta ante 429 (cuota) o 503 (saturado)."""
    c = cliente()
    for intento in range(len(ESPERAS) + 1):
        try:
            # store=False: Google no guarda la conversación; el historial lo enviamos nosotros.
            return c.interactions.create(model=config.GEMINI_MODEL, store=False, **kwargs)
        except Exception as e:
            codigo = codigo_de_error(e)
            if codigo not in CODIGOS_REINTENTABLES or intento == len(ESPERAS):
                raise LLMNoDisponible(f"{type(e).__name__}: {e}") from e
            log.warning("Gemini respondió %s; reintento en %s s", codigo, ESPERAS[intento])
            time.sleep(ESPERAS[intento])


def _paso_de_texto(tipo: str, texto: str) -> dict:
    return {"type": tipo, "content": [{"type": "text", "text": texto}]}


def armar_conversacion(historial: list[dict], mensaje_actual: str) -> list[dict]:
    """Convierte los últimos turnos y el mensaje actual al formato de la Interactions API."""
    pasos = [
        _paso_de_texto("user_input" if m["role"] == "user" else "model_output", m["content"])
        for m in historial[-MAX_TURNOS:]
        if m.get("content")
    ]
    return pasos + [_paso_de_texto("user_input", mensaje_actual)]


def generar(system_instruction: str, pasos: list[dict]) -> str:
    respuesta = crear_interaccion(system_instruction=system_instruction, input=pasos)
    texto = (respuesta.output_text or "").strip()
    if not texto:
        raise LLMNoDisponible("Gemini devolvió una respuesta vacía")
    return texto
