"""Front del asistente. Correr desde la raíz: streamlit run frontend/app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from backend import config  # noqa: E402
from backend.service import responder  # noqa: E402

EJEMPLOS = [
    "Quiero 2 bolsas de Café Molido Montaña de 500 g para Medellín, ¿cuánto cuesta con envío?",
    "¿Cuántos meses de garantía tiene una prensa francesa?",
    "¿Cuánto se demora un envío a Cali y cuánto cuesta?",
    "¿Puedo devolver un café si ya abrí la bolsa?",
    "¿Tienen el Café Volcán Nevado de 1 kg?",
]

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
    with st.container(border=True):
        st.markdown(f"**🧾 Cotización · envío a {order['city']}**")
        # Tabla en Markdown: usa el mismo tamaño de letra del chat y se lee bien proyectada.
        filas = ["| Producto | Cantidad | Precio | Subtotal |", "|:--|--:|--:|--:|"]
        for it in order["items"]:
            filas.append(f"| {it['name']} | {it['qty']} | {pesos(it['price_cop'])} "
                         f"| {pesos(it['price_cop'] * it['qty'])} |")
        st.markdown(sin_latex("\n".join(filas)))
        envio = "Gratis" if order["shipping_cop"] == 0 else pesos(order["shipping_cop"])
        c1, c2, c3 = st.columns(3)
        c1.metric("Subtotal", pesos(order["subtotal_cop"]))
        c2.metric("Envío", envio)
        c3.metric("Total", pesos(order["total_cop"]))


def mostrar_extras(msg: dict) -> None:
    if msg.get("order"):
        mostrar_cotizacion(msg["order"])
    if msg.get("sources"):
        with st.expander("Fuentes"):
            for s in msg["sources"]:
                st.markdown(f"**{s['doc']}**")
                st.markdown(sin_latex(s["snippet"].replace("#", "")))
    if msg.get("error"):
        st.caption("⚠️ " + ERRORES.get(msg["error"], "Hubo un problema técnico; intenta de nuevo."))


st.set_page_config(page_title="Café Antioqueño · Asistente", page_icon="☕", layout="centered")

if "messages" not in st.session_state:
    st.session_state.messages = []

with st.sidebar:
    st.header("☕ Café Antioqueño")
    if config.MOCK:
        st.warning("Modo demo (MOCK)")
    st.subheader("Preguntas de ejemplo")
    pendiente = None
    for i, ejemplo in enumerate(EJEMPLOS):
        if st.button(ejemplo, key=f"ej{i}", width="stretch"):
            pendiente = ejemplo
    st.divider()
    if st.button("🔄 Nueva conversación", width="stretch"):
        st.session_state.messages = []
        st.rerun()

st.title("Café Antioqueño · Asistente")
st.markdown("Pregúntame por nuestros cafés y accesorios, envíos, garantías y devoluciones, o pídeme una cotización.")

for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(sin_latex(msg["content"]))
        if msg["role"] == "assistant":
            mostrar_extras(msg)

escrito = st.chat_input("Escribe tu pregunta...")
mensaje = escrito or pendiente

if mensaje:
    historial = [{"role": m["role"], "content": m["content"]} for m in st.session_state.messages]
    st.session_state.messages.append({"role": "user", "content": mensaje})
    with st.chat_message("user"):
        st.markdown(sin_latex(mensaje))

    with st.chat_message("assistant"):
        with st.spinner("Buscando en los documentos de la tienda..."):
            resultado = responder(mensaje, historial)
        nuevo = {
            "role": "assistant",
            "content": resultado["answer"],
            "sources": resultado.get("sources") or [],
            "order": resultado.get("order"),
            "error": resultado.get("error"),
        }
        st.markdown(sin_latex(nuevo["content"]))
        mostrar_extras(nuevo)
    st.session_state.messages.append(nuevo)
