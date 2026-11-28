# Café Antioqueño: asistente de atención al cliente con RAG

Especificación para construir el proyecto completo (front y back). Léela completa antes de escribir código y sigue el orden de la sección 11. Si algo de esta spec choca con la documentación actual de una librería, gana la documentación; avisa qué cambiaste.

## 1. Objetivo

Un chat web para una tienda en línea **ficticia** de café y accesorios llamada Café Antioqueño. El asistente:

1. Responde preguntas sobre productos, envíos, garantías y devoluciones usando **solo** los documentos de la tienda (RAG).
2. Cita de qué documento sale cada respuesta.
3. Cotiza pedidos: suma productos y calcula el envío según la ciudad, con una herramienta (function calling), nunca con aritmética del modelo.
4. Si la respuesta no está en los documentos, dice que no tiene esa información en vez de inventar.

Es el trabajo final de un curso de IA (sistema de IA generativa). Se presenta en 5 minutos, así que debe ser fácil de explicar, fácil de correr y con una demo que no falle.

## 2. Decisiones fijas (no cambiarlas sin avisar)

- Python 3.10 o superior, multiplataforma (el equipo usa Windows y Mac): rutas con `pathlib`, sin scripts de bash.
- **Un solo programa:** el front (Streamlit) importa el backend como librería y llama una función. No hay FastAPI ni llamadas HTTP entre front y back.
- LLM: Gemini con el SDK oficial `google-genai` (`from google import genai`). La clave va en `GEMINI_API_KEY`. El nombre del modelo va en `GEMINI_MODEL` (variable de entorno, sin valor fijo en el código; ver sección 12).
- Embeddings: **locales** con `sentence-transformers` y el modelo `paraphrase-multilingual-MiniLM-L12-v2` (funciona en español y no gasta cuota de API).
- Base vectorial: Chroma persistente en la carpeta `.chroma/` (en `.gitignore`), con distancia coseno.
- Sin LangChain ni LlamaIndex: código directo y corto, para poder explicarlo línea por línea.
- Todos los datos son inventados, en español colombiano. Nada de información real de ninguna empresa.

## 3. Estructura del repositorio

```
cafe-antioqueno/
  backend/
    __init__.py
    config.py        # lee variables de entorno (.env) y rutas
    ingest.py        # construye el índice: python -m backend.ingest
    rag.py           # retrieve(query, k) -> lista de fragmentos
    tools.py         # cotizar_pedido(...)
    prompts.py       # SYSTEM_PROMPT
    llm.py           # cliente de Gemini con reintentos
    service.py       # responder(mensaje, historial) -> dict  (la API del backend)
    mock.py          # respuestas falsas para MOCK=1
  frontend/
    app.py           # streamlit run frontend/app.py
  data/
    catalogo.json
    tarifas_envio.json
    productos/       # una ficha .md por producto destacado
    politicas.md
    faq.md
  eval/
    preguntas.csv
    run_eval.py
  scripts/
    check_gemini.py  # prueba la clave y lista modelos disponibles
  tests/
    test_tools.py
  .streamlit/config.toml
  .env.example
  .gitignore
  requirements.txt
  README.md
  SPEC.md
```

`.gitignore` debe incluir: `.env`, `.chroma/`, `__pycache__/`, `.venv/`, `eval/resultados.csv`.

`.env.example`:

```
GEMINI_API_KEY=
GEMINI_MODEL=
MOCK=0
TOP_K=4
```

`requirements.txt` (sin fijar versiones salvo que algo se rompa): `streamlit`, `google-genai`, `chromadb`, `sentence-transformers`, `python-dotenv`, `pytest`.

## 4. Datos de la tienda

Los archivos viven en `data/`. Deben ser específicos (plazos, costos, condiciones), porque eso es justo lo que un chat genérico no sabe.

### 4.1 `catalogo.json`

Lista de 25 a 30 productos. Cada producto:

```json
{"id": "P012", "nombre": "Café Molido Montaña 500 g", "categoria": "cafe_molido", "presentacion": "bolsa 500 g", "precio_cop": 38000, "disponible": true}
```

- `id` con formato `P001`, `P002`, etc.
- `categoria` en: `cafe_grano`, `cafe_molido`, `accesorios`, `kits`.
- Al menos 2 productos con `"disponible": false` (sirven para probar preguntas trampa).
- Precios en pesos colombianos como entero, realistas para una tienda de café.
- **Producto ancla obligatorio:** `P012`, "Café Molido Montaña 500 g", 38000, disponible.

### 4.2 `tarifas_envio.json`

```json
{"envio_gratis_desde_cop": 150000, "ciudades": [{"ciudad": "Medellín", "costo_cop": 8000, "dias_habiles": "1-2"}]}
```

- 8 a 10 ciudades colombianas, con costos y plazos distintos.
- **Ciudad ancla obligatoria:** Medellín, 8000, "1-2".
- El umbral de envío gratis es 150000 sobre el subtotal de productos.

### 4.3 `productos/*.md`

15 fichas, una por producto (nombre de archivo = id en minúsculas, por ejemplo `p012.md`). Cada ficha, en español y de 150 a 250 palabras, con estas secciones: `# Nombre`, `Origen`, `Notas de sabor`, `Molienda recomendada`, `Cómo prepararlo`. Empieza con una línea `id: P012`.

### 4.4 `politicas.md`

Secciones con encabezados `##`: Envíos (cobertura, plazos, despacho, envío gratis), Garantía (qué cubre en accesorios, cuántos meses), Devoluciones (plazo en días, estado del producto, quién paga el flete, café abierto), Cancelaciones. Cifras concretas y coherentes con `tarifas_envio.json`.

### 4.5 `faq.md`

15 preguntas frecuentes. Formato: `### ¿Pregunta?` seguido de la respuesta en un párrafo corto. Que no contradigan a `politicas.md`.

### 4.6 Reglas de consistencia

- Las fichas y la FAQ usan los mismos nombres de producto que el catálogo.
- Los nombres de ciudad se escriben igual en políticas y en `tarifas_envio.json`.
- Un script o test simple debe validar: ids únicos, precios enteros positivos, las fichas apuntan a ids existentes.

## 5. Backend

### 5.1 Función pública

`backend/service.py` expone una sola función:

```python
def responder(mensaje: str, historial: list[dict]) -> dict:
    """historial: [{"role": "user" | "assistant", "content": str}, ...] (turnos previos, sin el mensaje actual)."""
```

Devuelve siempre este diccionario:

```python
{
  "answer": str,
  "sources": [{"doc": "politicas.md", "snippet": "texto de hasta 200 caracteres"}],
  "order": None | {
      "city": "Medellín",
      "items": [{"id": "P012", "name": "Café Molido Montaña 500 g", "qty": 2, "price_cop": 38000}],
      "subtotal_cop": 76000,
      "shipping_cop": 8000,
      "total_cop": 84000
  },
  "error": None | str   # por ejemplo "llm_unavailable"
}
```

Esta firma es el contrato entre front y back. No cambiarla sin avisar al equipo.

### 5.2 Ingesta (`ingest.py`)

- Comando: `python -m backend.ingest`. Idempotente: borra y reconstruye la colección.
- Lee `politicas.md`, `faq.md` y `productos/*.md`. El catálogo y las tarifas **no** se indexan (los usa la herramienta).
- Fragmentos: partir por encabezado (`##` o `###`); en la FAQ, un fragmento por pregunta con su respuesta. Si un fragmento pasa de unos 800 caracteres, partirlo con solapamiento de unos 80. Cada fragmento guarda como metadato el archivo de origen.
- Embeddings con `SentenceTransformer("paraphrase-multilingual-MiniLM-L12-v2")`, calculados por el código y pasados a Chroma (no usar la función de embeddings por defecto de Chroma).
- Al terminar imprime cuántos documentos y fragmentos indexó.

### 5.3 Recuperación (`rag.py`)

`retrieve(query, k=TOP_K)` devuelve una lista de `{"doc": str, "text": str, "score": float}` ordenada por similitud. Si el índice no existe, lanza un error claro que diga que hay que correr `python -m backend.ingest`.

### 5.4 Herramienta (`tools.py`)

```python
def cotizar_pedido(items: list[dict], ciudad: str) -> dict:
    """items: [{"id": "P012", "qty": 2}]. Devuelve el diccionario `order` de la sección 5.1, o un dict con "error"."""
```

Reglas:

- Lee `catalogo.json` y `tarifas_envio.json`.
- Valida: id existente, producto disponible, cantidad entera entre 1 y 50, lista de items no vacía.
- La ciudad se compara sin importar mayúsculas ni tildes (por ejemplo "medellin" = "Medellín").
- Si el subtotal es mayor o igual a `envio_gratis_desde_cop`, el envío es 0.
- Errores como diccionario, nunca excepciones: `{"error": "producto_no_existe", "id": "P999"}`, `{"error": "producto_no_disponible", "id": "..."}`, `{"error": "cantidad_invalida"}`, `{"error": "ciudad_no_cubierta", "ciudades_disponibles": [...]}`.
- El total lo calcula siempre esta función. El modelo nunca suma.

### 5.5 Prompt (`prompts.py`)

`SYSTEM_PROMPT` en español. Debe dejar claro que el asistente:

- Habla en español colombiano, amable y corto.
- Responde solo con la información de los fragmentos entregados; si no está, dice que no tiene esa información y sugiere contactar a la tienda. No inventa productos, precios, plazos ni políticas.
- Para cualquier precio total o costo de envío, usa la herramienta `cotizar_pedido`; nunca hace cuentas.
- Si faltan datos para cotizar (producto, cantidad o ciudad), los pregunta.
- No promete descuentos, fechas de entrega ni reembolsos que no estén en las políticas.
- Si la pregunta no tiene que ver con la tienda, lo dice amablemente y vuelve al tema de la tienda.

Los fragmentos recuperados se inyectan en el mensaje del usuario dentro de un bloque claramente delimitado (por ejemplo `<contexto>...</contexto>`), con el nombre del archivo de cada fragmento.

### 5.6 Cliente del LLM (`llm.py`) y flujo de `responder`

1. Recuperar los `TOP_K` fragmentos para el mensaje.
2. Armar la conversación: historial (últimos 6 turnos) más el mensaje actual con el contexto.
3. Llamar a Gemini con `system_instruction=SYSTEM_PROMPT` y `cotizar_pedido` declarada como herramienta (function calling del SDK `google-genai`; seguir la documentación actual para el flujo de llamada y respuesta de la función). Máximo 3 rondas de herramienta.
4. Si hubo una llamada exitosa a `cotizar_pedido`, el campo `order` de la respuesta es su resultado.
5. `sources` son los fragmentos recuperados, sin repetir archivo, con `snippet` de hasta 200 caracteres.
6. Reintentar hasta 2 veces con espera creciente ante errores 429 o 503 del API. Si sigue fallando, devolver `error: "llm_unavailable"` y un `answer` amable ("No pude responder ahora, intenta de nuevo en un momento"). `responder` nunca lanza excepciones al front.
7. Imprimir en consola (log simple) la pregunta, los archivos recuperados y las llamadas a la herramienta. Sirve para depurar y para la demo.

### 5.7 Modo mock (`mock.py`)

Con `MOCK=1`, `responder` no llama a Gemini ni a Chroma: devuelve 4 o 5 respuestas fijas según palabras clave del mensaje (una con `order`, una con `sources`, una con `error`, una genérica). Permite desarrollar el front sin clave y sin internet.

## 6. Front (Streamlit)

`frontend/app.py`, se corre desde la raíz con `streamlit run frontend/app.py`. Al inicio agrega la raíz del repo a `sys.path` para poder hacer `from backend.service import responder`.

Requisitos:

- Título "Café Antioqueño · Asistente" y una línea de descripción.
- Chat con `st.chat_message` y `st.chat_input`; el historial vive en `st.session_state` y se envía a `responder` en cada turno (sin el mensaje actual).
- Mientras espera la respuesta, muestra un spinner.
- Cada respuesta del asistente muestra el texto y, debajo, un `st.expander("Fuentes")` con el archivo y el fragmento de cada fuente (solo si hay fuentes).
- Si `order` no es None, muestra una tarjeta de cotización: tabla con producto, cantidad, precio y subtotal por línea, y luego subtotal, envío, total y ciudad. Dinero con formato colombiano: `$84.000`. Envío en 0 se muestra como "Gratis".
- Si `error` no es None, muestra un aviso discreto y no rompe el chat.
- Barra lateral: 5 preguntas de ejemplo que al hacer clic se envían como mensaje (incluir una cotización, una de garantía, una de envíos y una trampa), un botón "Nueva conversación" que borra el historial, y una etiqueta "Modo demo (MOCK)" visible solo si `MOCK=1`.
- Tema cálido de café en `.streamlit/config.toml` (colores sobrios; fondo claro, acento café). Sin dependencias de CSS extra.
- Debe verse bien en una pantalla proyectada: texto legible, sin elementos diminutos.

## 7. Evaluación (`eval/`)

- `preguntas.csv` con 12 preguntas y columnas `id,tipo,pregunta,respuesta_esperada`. Tipos: 8 `datos` (precios, envío a una ciudad, envío gratis, garantía, devoluciones, molienda recomendada, disponibilidad, una cotización completa), 2 `fuera_de_tema`, 2 `trampa` (un producto o ciudad que no existe). La columna `respuesta_esperada` resume la respuesta correcta según los datos; las preguntas deben ser coherentes con el contenido real de `data/`.
- `run_eval.py` ejecuta `responder` para cada pregunta (con `historial=[]`) y escribe `eval/resultados.csv` con columnas: `id, tipo, pregunta, respuesta, fuentes, total_cop, correcta`. La columna `correcta` queda vacía para que el equipo la marque a mano.
- Las respuestas de un chat genérico se pegan a mano en una columna extra, para la comparación de la presentación.

## 8. Pruebas (`tests/test_tools.py`)

Con `pytest`, sin red. Mínimo estos casos para `cotizar_pedido`:

1. Ancla: 2 unidades de `P012` a Medellín da subtotal 76000, envío 8000, total 84000.
2. Ciudad escrita sin tilde y en minúsculas ("medellin") se reconoce.
3. Subtotal por encima del umbral da envío 0.
4. Producto inexistente devuelve `producto_no_existe`.
5. Producto no disponible devuelve `producto_no_disponible`.
6. Cantidad 0 o negativa devuelve `cantidad_invalida`.
7. Ciudad desconocida devuelve `ciudad_no_cubierta` con la lista de ciudades.
8. Lista de items vacía devuelve error.

Más una prueba que valide la consistencia de los datos (sección 4.6).

## 9. Criterios de aceptación

El trabajo está listo cuando todo esto se cumple:

- [ ] Desde cero: crear venv, `pip install -r requirements.txt`, copiar `.env.example` a `.env` con la clave, `python -m backend.ingest` y `streamlit run frontend/app.py` funcionan sin pasos extra.
- [ ] `MOCK=1` permite usar el front sin clave ni internet.
- [ ] "Quiero 2 bolsas de Café Molido Montaña de 500 g para Medellín, ¿cuánto cuesta con envío?" responde con total 84000 y muestra la tarjeta de cotización.
- [ ] Una pregunta sobre devoluciones responde con datos de `politicas.md` y muestra esa fuente.
- [ ] Una pregunta trampa (producto inexistente) recibe "no tengo esa información" sin inventar.
- [ ] Una pregunta fuera de tema se redirige amablemente.
- [ ] `pytest` pasa.
- [ ] Una respuesta típica tarda menos de 10 segundos.
- [ ] Si se quita internet o la clave falla, el chat muestra el aviso amable y no se cae.
- [ ] El README explica la instalación en Windows y en Mac, cómo sacar la clave de Gemini, cómo correr cada comando y cómo reconstruir el índice.

## 10. Fuera de alcance

Pagos, cuentas de usuario, base de datos relacional, despliegue en la nube, voz, imágenes, memoria entre sesiones, streaming de tokens, autenticación, FastAPI. No agregarlos.

## 11. Orden de trabajo

Haz commits pequeños, uno por hito, y no avances al siguiente hito sin que el anterior corra:

1. Estructura de carpetas, `config.py`, `.env.example`, `.gitignore`, `requirements.txt`, `mock.py` y `service.py` con el modo mock, y el front completo funcionando contra el mock.
2. Datos de la tienda (sección 4) más la prueba de consistencia. Deja los datos listos para que una persona del equipo los revise a mano.
3. `ingest.py` y `rag.py`, probados con consultas directas desde consola.
4. `scripts/check_gemini.py`, `llm.py`, `prompts.py` y `responder` sin herramienta (solo RAG).
5. `tools.py` con sus pruebas, y function calling integrado en `responder`.
6. `eval/` y revisión de las 12 preguntas.
7. README y ajustes finales de la interfaz.

## 12. Notas sobre Gemini

- No escribas un nombre de modelo fijo en el código: lee `GEMINI_MODEL`. Los nombres de modelo cambian con frecuencia.
- `scripts/check_gemini.py` debe: leer la clave, listar los modelos disponibles que soportan generar contenido, hacer una llamada de prueba con el modelo de `GEMINI_MODEL` e imprimir la respuesta o el error con un mensaje útil (clave inválida, modelo inexistente, cuota agotada).
- La capa gratuita tiene límites bajos de peticiones por minuto y por día, que cambian por modelo. Por eso el cliente reintenta con espera y el front debe tolerar el error de cuota.
- Verifica la forma actual de usar function calling con `google-genai` en la documentación oficial antes de implementarlo.
