"""Prueba la clave de Gemini y lista los modelos disponibles. Uso: python scripts/check_gemini.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from google import genai  # noqa: E402
from google.genai import types  # noqa: E402

from backend import config  # noqa: E402
from backend.llm import codigo_de_error  # noqa: E402


def explicar(e: Exception) -> str:
    codigo, detalle = codigo_de_error(e), str(e)
    if codigo in (401, 403) or "API key not valid" in detalle or "API_KEY_INVALID" in detalle:
        return "Clave inválida o sin permisos. Revisa GEMINI_API_KEY en .env (se crea en https://aistudio.google.com/apikey)."
    if codigo == 404:
        return "El modelo no existe. Copia en GEMINI_MODEL uno de los nombres de la lista."
    if codigo == 429:
        return "Cuota agotada (límite por minuto o por día). Espera un momento o cambia de modelo."
    if codigo == 503:
        return "El modelo está saturado. Intenta de nuevo en un momento."
    if codigo is None:
        return "No hubo respuesta del servidor. Revisa tu conexión a internet."
    return "La API devolvió un error; revisa el detalle."


def main() -> int:
    if not config.GEMINI_API_KEY:
        print("Falta GEMINI_API_KEY. Copia .env.example a .env y pega tu clave.")
        return 1
    cliente = genai.Client(api_key=config.GEMINI_API_KEY, http_options=types.HttpOptions(timeout=30_000))

    print("Modelos disponibles que generan contenido:")
    try:
        for m in cliente.models.list():
            if "generateContent" in (m.supported_actions or []):
                print("  -", m.name.removeprefix("models/"))
    except Exception as e:
        print(f"\nERROR al listar modelos: {explicar(e)}\nDetalle: {e}")
        return 1

    if not config.GEMINI_MODEL:
        print("\nFalta GEMINI_MODEL en .env. Elige un modelo de la lista.")
        return 1

    print(f"\nProbando el modelo '{config.GEMINI_MODEL}'...")
    try:
        r = cliente.interactions.create(model=config.GEMINI_MODEL, input="Saluda en una frase corta.", store=False)
    except Exception as e:
        print(f"ERROR: {explicar(e)}\nDetalle: {e}")
        return 1
    print("Respuesta:", r.output_text)
    print("\nTodo listo.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
