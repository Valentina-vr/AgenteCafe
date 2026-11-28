"""Cliente de Gemini (SDK google-genai, Interactions API) con reintentos."""
import json
import logging
import time
from functools import lru_cache

from google import genai
from google.genai import types

from backend import config
from backend.tools import cotizar_pedido

log = logging.getLogger("cafe")

ESPERAS = (2, 4)  # segundos: hasta 2 reintentos con espera creciente
CODIGOS_REINTENTABLES = {429, 503}
TIMEOUT_MS = 20_000
MAX_TURNOS = 6
MAX_RONDAS_HERRAMIENTA = 3

HERRAMIENTA_COTIZAR = {
    "type": "function",
    "name": "cotizar_pedido",
    "description": "Calcula subtotal, costo de envío y total de un pedido de la tienda. "
                   "Usar siempre que se pida un precio total o el costo de envío de un pedido.",
    "parameters": {
        "type": "object",
        "properties": {
            "items": {
                "type": "array",
                "description": "Productos del pedido",
                "items": {
                    "type": "object",
                    "properties": {
                        "id": {"type": "string", "description": "Id del catálogo, por ejemplo P012"},
                        "qty": {"type": "integer", "description": "Cantidad, entre 1 y 50"},
                    },
                    "required": ["id", "qty"],
                },
            },
            "ciudad": {"type": "string", "description": "Ciudad de entrega, tal como la dijo el cliente"},
        },
        "required": ["items", "ciudad"],
    },
}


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


def ejecutar_herramienta(nombre: str, argumentos: dict) -> dict:
    """Ejecuta la función que pidió el modelo. Los errores vuelven como diccionario."""
    if nombre != "cotizar_pedido":
        return {"error": "herramienta_desconocida"}
    try:
        return cotizar_pedido(argumentos.get("items"), argumentos.get("ciudad"))
    except Exception as e:
        log.error("Error en cotizar_pedido: %s", e)
        return {"error": "argumentos_invalidos"}


def generar(system_instruction: str, pasos: list[dict]) -> tuple[str, dict | None]:
    """Conversa con Gemini, atendiendo hasta MAX_RONDAS_HERRAMIENTA llamadas a la herramienta.
    Devuelve (texto de la respuesta, última cotización exitosa o None)."""
    pasos = list(pasos)
    order = None
    for ronda in range(MAX_RONDAS_HERRAMIENTA + 1):
        respuesta = crear_interaccion(system_instruction=system_instruction, input=pasos, tools=[HERRAMIENTA_COTIZAR])
        llamadas = [p for p in respuesta.steps or [] if p.type == "function_call"]
        if not llamadas or ronda == MAX_RONDAS_HERRAMIENTA:
            break
        # Se devuelven los pasos del modelo tal cual (incluida la firma de "pensamiento") y luego los resultados.
        pasos += [p.model_dump(mode="json", by_alias=True, exclude_none=True) for p in respuesta.steps]
        for llamada in llamadas:
            resultado = ejecutar_herramienta(llamada.name, llamada.arguments or {})
            log.info("Herramienta %s(%s) -> %s", llamada.name,
                     json.dumps(llamada.arguments, ensure_ascii=False), json.dumps(resultado, ensure_ascii=False))
            if "error" not in resultado:
                order = resultado
            pasos.append({
                "type": "function_result",
                "name": llamada.name,
                "call_id": llamada.id,
                "result": [{"type": "text", "text": json.dumps(resultado, ensure_ascii=False)}],
            })

    texto = (respuesta.output_text or "").strip()
    if not texto:
        if order is None:
            raise LLMNoDisponible("Gemini devolvió una respuesta vacía")
        texto = "Esta es la cotización de tu pedido."
    return texto, order
