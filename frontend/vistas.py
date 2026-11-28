"""Bloques HTML del front (solo presentación). Los estilos están en estilos.css."""
import base64
import re
from html import escape
from pathlib import Path

ESTILOS = Path(__file__).resolve().parent / "estilos.css"
ASSETS = ESTILOS.parent / "assets"
# Primer logo que exista en frontend/assets/ (o None si todavía no hay).
LOGO = next((str(ASSETS / n) for n in ("logo.png", "logo.svg", "logo.jpg") if (ASSETS / n).exists()), None)

# Trazos de los iconos (SVG de línea, 24x24)
ICONOS = {
    "recibo": '<path d="M6 3h12v18l-3-2-3 2-3-2-3 2z M9 8h6 M9 12h6"/>',
    "taza": '<path d="M5 8h12v6a5 5 0 01-5 5H10a5 5 0 01-5-5z M17 10h2a2 2 0 010 4h-2 M8 3v2 M12 3v2"/>',
    "camion": '<path d="M2 7h11v9H2z M13 10h4l3 3v3h-7z"/><circle cx="6.5" cy="18" r="1.8"/><circle cx="17" cy="18" r="1.8"/>',
    "lugar": '<path d="M12 21s7-6 7-11a7 7 0 10-14 0c0 5 7 11 7 11z"/><circle cx="12" cy="10" r="2.5"/>',
    "documento": '<path d="M7 3h7l5 5v13H7z M14 3v5h5"/>',
}


def icono(nombre: str, tam: int = 20, color: str = "") -> str:
    """Icono como <img> con el SVG embebido: así Streamlit no lo filtra al limpiar el HTML."""
    color = color or {"recibo": "#D7AA80", "lugar": "#D7AA80", "documento": "#3C5655"}.get(nombre, "#A62F20")
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">{ICONOS[nombre]}</svg>')
    datos = base64.b64encode(svg.encode()).decode()
    return f'<img class="icono" src="data:image/svg+xml;base64,{datos}" width="{tam}" height="{tam}" alt="">'


def logo_html() -> str:
    if not LOGO:
        return '<div class="medallon"><span>☕</span></div>'
    ruta = Path(LOGO)
    tipo = {".png": "png", ".svg": "svg+xml", ".jpg": "jpeg"}[ruta.suffix.lower()]
    datos = base64.b64encode(ruta.read_bytes()).decode()
    return (f'<div class="medallon"><img src="data:image/{tipo};base64,{datos}" '
            'alt="Logo de Café Antioqueño"></div>')


def marca() -> str:
    return (f'<div class="marca">{logo_html()}<div><span class="nombre">Café Antioqueño</span>'
            '<span class="subnombre">Asistente de la tienda</span></div></div>')


PIE_BARRA = """
<div class="pie-barra">
  <div class="estado"><span class="punto"></span>Responde con los documentos</div>
  <p>Cita la fuente, cotiza con una herramienta y admite cuando no tiene la información.</p>
  <small>Proyecto académico · datos ficticios</small>
</div>
"""

BARRA_MOVIL = """
<div class="barra-movil">
  {logo}
  <div><span class="nombre">Café Antioqueño</span><span class="subnombre"><span class="punto"></span>Asistente en línea</span></div>
</div>
"""

AVISO_LEGAL = ('<p class="aviso-legal">Las respuestas se basan solo en los documentos de la tienda. '
               'Tienda ficticia con fines académicos.</p>')

BIENVENIDA = f"""
<div class="portada">
  <span class="antetitulo">ASISTENTE DE LA TIENDA</span>
  <h1>Un café, una duda, una cotización</h1>
  <p>Pregúntame por nuestros cafés y accesorios, envíos, garantías y devoluciones, o pídeme que calcule el total de tu pedido.</p>
</div>
<div class="tarjetas">
  <div><span class="circulo">{icono("taza", 22)}</span><strong>Productos</strong><span>Origen, notas de sabor y cómo preparar cada café.</span></div>
  <div><span class="circulo">{icono("camion", 22)}</span><strong>Envíos y políticas</strong><span>Ciudades, plazos, garantías y devoluciones.</span></div>
  <div><span class="circulo">{icono("recibo", 22, "#A62F20")}</span><strong>Cotizaciones</strong><span>Dime producto, cantidad y ciudad, y calculo el total.</span></div>
</div>
"""


def encabezado(modo_demo: bool) -> str:
    estado = "Modo demo" if modo_demo else "En línea"
    return ('<div class="encabezado"><div><h1>Asistente de Café Antioqueño</h1>'
            '<span>Cafés, accesorios, envíos, garantías y devoluciones</span></div>'
            f'<span class="insignia"><span class="punto"></span>{estado}</span></div>')


def burbuja_cliente(texto: str) -> str:
    return f'<div class="burbuja">{escape(texto)}</div>'


def pesos(valor: int) -> str:
    return "$" + f"{valor:,}".replace(",", ".")


def recibo(order: dict) -> str:
    filas = "".join(
        f'<tr><td>{escape(it["name"])}<small>{it["qty"]} × {pesos(it["price_cop"])}</small></td>'
        f'<td class="col">{it["qty"]}</td><td class="col">{pesos(it["price_cop"])}</td>'
        f'<td class="importe">{pesos(it["price_cop"] * it["qty"])}</td></tr>'
        for it in order["items"]
    )
    envio = '<span class="gratis">Gratis</span>' if order["shipping_cop"] == 0 else pesos(order["shipping_cop"])
    return f"""
<div class="cotizacion">
  <header><span>{icono("recibo")}Cotización</span><span>{icono("lugar", 18)}{escape(order["city"])}</span></header>
  <table>
    <thead><tr><th>Producto</th><th class="col">Cant.</th><th class="col">Precio</th><th>Subtotal</th></tr></thead>
    <tbody>{filas}</tbody>
  </table>
  <div class="resumen">
    <div><span>Subtotal</span><span>{pesos(order["subtotal_cop"])}</span></div>
    <div><span>Envío</span><span>{envio}</span></div>
    <div class="total"><span>Total</span><span>{pesos(order["total_cop"])}</span></div>
  </div>
</div>
"""


def fragmento(doc: str, texto: str) -> str:
    limpio = re.sub(r"[#*]+", "", texto)
    return (f'<div class="fragmento"><span>{icono("documento", 16)}{escape(doc)}</span>'
            f'<p>{escape(limpio)}…</p></div>')
