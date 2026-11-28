"""Herramienta de cotización. El total lo calcula siempre este código, nunca el modelo."""
import json
import unicodedata

from backend import config


def _normalizar(texto: str) -> str:
    sin_tildes = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    return " ".join(sin_tildes.lower().split())


def _cargar(ruta):
    return json.loads(ruta.read_text(encoding="utf-8"))


def cotizar_pedido(items: list[dict], ciudad: str) -> dict:
    """items: [{"id": "P012", "qty": 2}]. Devuelve el diccionario `order` de la sección 5.1, o un dict con "error"."""
    catalogo = {p["id"]: p for p in _cargar(config.CATALOGO_PATH)}
    tarifas = _cargar(config.TARIFAS_PATH)

    if not isinstance(items, list) or not items:
        return {"error": "sin_items"}

    lineas = []
    for item in items:
        pid = str(item.get("id", "")).strip().upper() if isinstance(item, dict) else ""
        qty = item.get("qty") if isinstance(item, dict) else None
        if pid not in catalogo:
            return {"error": "producto_no_existe", "id": pid}
        producto = catalogo[pid]
        if not producto["disponible"]:
            return {"error": "producto_no_disponible", "id": pid}
        if isinstance(qty, float) and qty.is_integer():  # el modelo a veces manda 2.0
            qty = int(qty)
        if isinstance(qty, bool) or not isinstance(qty, int) or not 1 <= qty <= 50:
            return {"error": "cantidad_invalida"}
        lineas.append({"id": pid, "name": producto["nombre"], "qty": qty, "price_cop": producto["precio_cop"]})

    destino = next((c for c in tarifas["ciudades"] if _normalizar(c["ciudad"]) == _normalizar(str(ciudad or ""))), None)
    if destino is None:
        return {"error": "ciudad_no_cubierta", "ciudades_disponibles": [c["ciudad"] for c in tarifas["ciudades"]]}

    subtotal = sum(l["qty"] * l["price_cop"] for l in lineas)
    envio = 0 if subtotal >= tarifas["envio_gratis_desde_cop"] else destino["costo_cop"]
    return {
        "city": destino["ciudad"],
        "items": lineas,
        "subtotal_cop": subtotal,
        "shipping_cop": envio,
        "total_cop": subtotal + envio,
    }
