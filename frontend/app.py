"""Front del asistente. Correr desde la raíz: streamlit run frontend/app.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import streamlit as st  # noqa: E402

from backend import config  # noqa: E402
from backend.service import responder  # noqa: E402
from frontend import vistas  # noqa: E402

AVATAR_ASISTENTE = ":material/local_cafe:"

# (texto del botón, icono, pregunta que se envía)
EJEMPLOS = [
    ("Cotizar un pedido", ":material/receipt_long:",
     "Quiero 2 bolsas de Café Molido Montaña de 500 g para Medellín, ¿cuánto cuesta con envío?"),
    ("Garantía", ":material/verified_user:", "¿Cuántos meses de garantía tiene una prensa francesa?"),
    ("Envío a Cali", ":material/local_shipping:", "¿Cuánto se demora un envío a Cali y cuánto cuesta?"),
    ("Devolver café abierto", ":material/undo:", "¿Puedo devolver un café si ya abrí la bolsa?"),
    ("Producto misterioso", ":material/help:", "¿Tienen el Café Volcán Nevado de 1 kg?"),
]

# Sugerencias de la pantalla de bienvenida: (texto del botón, pregunta que se envía)
SUGERENCIAS = [
    ("¿Cuánto cuesta enviar a Cali?", "¿Cuánto cuesta enviar a Cali?"),
    ("¿Cuántos meses de garantía tiene una prensa francesa?", EJEMPLOS[1][2]),
    ("Cotiza 2 bolsas de Café Molido Montaña 500 g para Medellín",
     "Cotiza 2 bolsas de Café Molido Montaña 500 g para Medellín"),
]

ERRORES = {
    "llm_unavailable": "El asistente no está disponible en este momento. Intenta de nuevo en unos segundos.",
    "index_missing": "Falta construir el índice: corre `python -m backend.ingest`.",
}


def sin_latex(texto: str) -> str:
    """Escapa el signo $: sin esto, Streamlit toma el texto entre dos precios como una fórmula."""
    return texto.replace("\\$", "$").replace("$", "\\$")


def preguntar(pregunta: str) -> None:
    """Deja una pregunta lista para enviarse en la siguiente ejecución (clic en un botón)."""
    st.session_state.pendiente = pregunta


def nueva_conversacion() -> None:
    st.session_state.messages = []


def mostrar_fuentes(fuentes: list[dict], indice: int) -> None:
    """Una píldora por archivo; al elegirla se muestra el fragmento usado."""
    extractos = {f["doc"]: f["snippet"] for f in fuentes}
    with st.container(key=f"fuentes_{indice}", horizontal=True, vertical_alignment="center"):
        st.html('<span class="etiqueta-fuentes">Fuentes</span>', width="content")
        elegida = st.pills(
            "Fuentes", list(extractos), format_func=lambda d: f":material/description: {d}",
            key=f"pildoras_{indice}", label_visibility="collapsed",
        )
    if elegida:
        st.html(vistas.fragmento(elegida, extractos[elegida]))


def mostrar_mensaje(msg: dict, indice: int) -> None:
    if msg["role"] == "user":
        with st.container(key=f"usuario_{indice}"):
            st.html(vistas.burbuja_cliente(msg["content"]))
        return

    with st.container(key=f"asistente_{indice}"):
        with st.chat_message("assistant", avatar=AVATAR_ASISTENTE):
            st.markdown(sin_latex(msg["content"]))
            if msg.get("order"):
                st.html(vistas.recibo(msg["order"]))
            if msg.get("sources"):
                mostrar_fuentes(msg["sources"], indice)
            if msg.get("error"):
                st.caption("⚠️ " + ERRORES.get(msg["error"], "Hubo un problema técnico; intenta de nuevo."))


def barra_lateral() -> None:
    with st.sidebar:
        st.html(vistas.marca())
        if config.MOCK:
            st.badge("Modo demo (MOCK)", icon=":material/science:", color="orange")
        st.button("Nueva conversación", icon=":material/add_comment:", type="primary",
                  width="stretch", on_click=nueva_conversacion)
        with st.container(key="ejemplos"):
            st.html('<span class="titulo-ejemplos">PREGUNTAS DE EJEMPLO</span>')
            for i, (etiqueta, icono, pregunta) in enumerate(EJEMPLOS):
                st.button(etiqueta, key=f"ej{i}", icon=icono, help=pregunta, width="stretch",
                          on_click=preguntar, args=(pregunta,))
        with st.container(key="pie"):
            st.html(vistas.PIE_BARRA)


def bienvenida() -> None:
    with st.container(key="bienvenida"):
        st.html(vistas.BIENVENIDA)
        st.html('<span class="prueba">Prueba preguntando</span>')
        with st.container(key="sugerencias", horizontal=True, horizontal_alignment="center"):
            for i, (etiqueta, pregunta) in enumerate(SUGERENCIAS):
                st.button(etiqueta, key=f"sug{i}", on_click=preguntar, args=(pregunta,))


st.set_page_config(page_title="Café Antioqueño · Asistente", page_icon=vistas.LOGO or "☕",
                   layout="wide", initial_sidebar_state=330)
st.html(vistas.ESTILOS)

st.session_state.setdefault("messages", [])

barra_lateral()

with st.bottom:
    with st.container(key="entrada"):
        # Atajos solo para pantallas angostas (en computador están en la barra lateral).
        with st.container(key="atajos", horizontal=True, wrap=False):
            for i, (etiqueta, _, pregunta) in enumerate(EJEMPLOS[:4]):
                st.button(etiqueta, key=f"atajo{i}", on_click=preguntar, args=(pregunta,))
        escrito = st.chat_input("Escribe tu pregunta...")
        st.html(vistas.AVISO_LEGAL)

mensaje = escrito or st.session_state.pop("pendiente", None)

st.html(vistas.BARRA_MOVIL.format(logo=vistas.logo_html()))

if not st.session_state.messages and not mensaje:
    bienvenida()
else:
    st.html(vistas.encabezado(config.MOCK))
    with st.container(key="conversacion"):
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
