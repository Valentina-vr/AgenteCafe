"""Configuración: variables de entorno (.env) y rutas del proyecto."""
import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATA_DIR = ROOT / "data"
PRODUCTOS_DIR = DATA_DIR / "productos"
CATALOGO_PATH = DATA_DIR / "catalogo.json"
TARIFAS_PATH = DATA_DIR / "tarifas_envio.json"
CHROMA_DIR = ROOT / ".chroma"
COLLECTION_NAME = "cafe_antioqueno"

EMBED_MODEL = "paraphrase-multilingual-MiniLM-L12-v2"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "").strip()
MOCK = os.getenv("MOCK", "0").strip() == "1"
TOP_K = int(os.getenv("TOP_K", "4") or 4)
