"""Front del asistente. Correr desde la raíz: streamlit run frontend/app.py"""
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from backend import config  # noqa: E402
from backend.service import responder  # noqa: E402

ESTILOS = Path(__file__).resolve().parent / "estilos.css"
ASSETS = ESTILOS.parent / "assets"
# Primer logo que exista en frontend/assets/ (o None si todavía no hay).
LOGO = next((str(ASSETS / n) for n in ("logo.png", "logo.svg", "logo.jpg") if (ASSETS / n).exists()), None)
AVATARES = {"user": ":material/person:", "assistant": ":material/local_cafe:"}
CLAVES = {"user": "usuario", "assistant": "asistente"}  # clase CSS de cada burbuja

# (texto del botón, icono, pregunta que se envía)
EJEMPLOS = [
    ("Cotizar un pedido", ":material/receipt_long:",
     "Quiero 2 bolsas de Café Molido Montaña de 500 g para Medellín, ¿cuánto cuesta con envío?"),
    ("Garantía", ":material/verified:", "¿Cuántos meses de garantía tiene una prensa francesa?"),
    ("Envío a Cali", ":material/local_shipping:", "¿Cuánto se demora un envío a Cali y cuánto cuesta?"),
    ("Devolver café abierto", ":material/undo:", "¿Puedo devolver un café si ya abrí la bolsa?"),
    ("Producto misterioso", ":material/help:", "¿Tienen el Café Volcán Nevado de 1 kg?"),
]

BIENVENIDA = """
<div class="bienvenida">
  <div><span>🫘</span><strong>Productos</strong><small>Origen, notas de sabor y cómo preparar cada café.</small></div>
  <div><span>🚚</span><strong>Envíos y políticas</strong><small>Ciudades, plazos, garantías y devoluciones.</small></div>
  <div><span>🧾</span><strong>Cotizaciones</strong><small>Dime producto, cantidad y ciudad, y calculo el total.</small></div>
</div>
"""

ERRORES = {
    "llm_unavailable": "El asistente no está disponible en este momento. Intenta de nuevo en unos segundos.",
    "index_missing": "Falta construir el índice: corre `python -m backend.ingest`.",
}


def pesos(valor: int) -> str:
    return "$" + f"{valor:,}".replace(",", ".")


def sin_latex(texto: str) -> str:
    """Escapa el signo $: sin esto, Streamlit toma el texto entre dos precios como una fórmula."""
    return texto.replace("\\$", "$").replace("$", "\\$")


def mostrar_cotizacion(order: dict) -> None:
    filas = "".join(
        f"<tr><td>{escape(it['name'])}</td><td>{it['qty']}</td><td>{pesos(it['price_cop'])}</td>"
        f"<td>{pesos(it['price_cop'] * it['qty'])}</td></tr>"
        for it in order["items"]
    )
    envio = '<span class="gratis">Gratis</span>' if order["shipping_cop"] == 0 else pesos(order["shipping_cop"])
    st.html(f"""
<div class="cotizacion">
  <header><span>🧾 Cotización</span><span>📍 {escape(order['city'])}</span></header>
  <table>
    <thead><tr><th>Producto</th><th>Cantidad</th><th>Precio</th><th>Subtotal</th></tr></thead>
    <tbody>{filas}</tbody>
  </table>
  <div class="resumen">
    <div><span>Subtotal</span><span>{pesos(order['subtotal_cop'])}</span></div>
    <div><span>Envío</span><span>{envio}</span></div>
    <div class="total"><span>Total</span><span>{pesos(order['total_cop'])}</span></div>
  </div>
</div>
""")


def mostrar_mensaje(msg: dict, indice: int) -> None:
    rol = msg["role"]
    with st.container(key=f"{CLAVES[rol]}_{indice}"):
        with st.chat_message(rol, avatar=AVATARES[rol]):
            st.markdown(sin_latex(msg["content"]))
            if msg.get("order"):
                mostrar_cotizacion(msg["order"])
            if msg.get("sources"):
                with st.expander("Fuentes", icon=":material/description:"):
                    for s in msg["sources"]:
                        st.markdown(f":blue-badge[{s['doc']}]")
                        st.markdown(sin_latex(s["snippet"].replace("#", "")))
            if msg.get("error"):
                st.caption("⚠️ " + ERRORES.get(msg["error"], "Hubo un problema técnico; intenta de nuevo."))


st.set_page_config(page_title="Café Antioqueño · Asistente", page_icon=LOGO or "☕", layout="centered")
st.html(ESTILOS)

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    if LOGO:
        with st.container(key="logo"):  # medallón claro (ver estilos.css): el logo es oscuro
            st.image(LOGO, width="stretch")
    else:
        st.header("☕ Café Antioqueño")
    if config.MOCK:
        st.badge("Modo demo (MOCK)", icon=":material/science:", color="orange")
    st.caption("PREGUNTAS DE EJEMPLO")
    pendiente = None
    for i, (etiqueta, icono, pregunta) in enumerate(EJEMPLOS):
        if st.button(etiqueta, key=f"ej{i}", icon=icono, help=pregunta, width="stretch"):
            pendiente = pregunta
    st.divider()
    if st.button("Nueva conversación", icon=":material/add_comment:", type="primary", width="stretch"):
        st.session_state.messages = []
        st.rerun()

with st.container(key="hero"):
    st.title("Café Antioqueño · Asistente", anchor=False)
    st.markdown("Pregúntame por nuestros cafés y accesorios, envíos, garantías y devoluciones, o pídeme una cotización.")

escrito = st.chat_input("Escribe tu pregunta...")
mensaje = escrito or pendiente

if not st.session_state.messages and not mensaje:
    st.html(BIENVENIDA)

for i, msg in enumerate(st.session_state.messages):
    mostrar_mensaje(msg, i)

if mensaje:
    historial = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
    st.session_state.messages.append({"role": "user", "content": mensaje})
    posicion = len(st.session_state.messages)
    mostrar_mensaje(st.session_state.messages[-1], posicion - 1)

    espera = st.empty()
    with espera, st.spinner("Buscando en los documentos de la tienda..."):
        resultado = responder(mensaje, historial)
    espera.empty()
    nuevo = {
        "role": "assistant",
        "content": resultado["answer"],
        "sources": resultado.get("sources") or [],
        "order": resultado.get("order"),
        "error": resultado.get("error"),
    }
    st.session_state.messages.append(nuevo)
    mostrar_mensaje(nuevo, posicion)
