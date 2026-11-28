<p align="center">
  <img src="frontend/assets/logo.png" alt="Logo de Café Antioqueño" width="180">
</p>

<h1 align="center">Café Antioqueño · Asistente con RAG</h1>

<p align="center">Chat de atención al cliente para una tienda <b>ficticia</b> de café y accesorios.<br>
Trabajo final de un curso de IA: un sistema de IA generativa con recuperación de documentos y uso de herramientas.</p>

## Contenido

- [El problema](#el-problema)
- [Funcionalidades](#funcionalidades)
- [Arquitectura](#arquitectura)
- [Tecnologías](#tecnologías)
- [Estructura del proyecto](#estructura-del-proyecto)
- [Datos de la tienda](#datos-de-la-tienda)
- [Instalación](#instalación)
- [Uso](#uso)
- [Pruebas y evaluación](#pruebas-y-evaluación)
- [Antes de la presentación](#antes-de-la-presentación)
- [Problemas comunes](#problemas-comunes)
- [Alcance y limitaciones](#alcance-y-limitaciones)

## El problema

Un chat genérico no conoce los precios, las tarifas ni las políticas de una tienda concreta, y cuando no sabe algo tiende a inventarlo. Este asistente:

1. Responde sobre productos, envíos, garantías y devoluciones usando **solo** los documentos de la tienda (RAG).
2. **Cita** de qué documento sale cada respuesta.
3. **Cotiza** pedidos con una función de código: el modelo nunca hace las cuentas.
4. **Admite** cuando no tiene la información, en vez de inventar.

## Funcionalidades

| Funcionalidad | Detalle |
|---|---|
| Preguntas sobre la tienda | Productos, origen, preparación, envíos, garantías, devoluciones y cancelaciones |
| Fuentes consultables | Cada respuesta muestra los archivos recuperados; al elegir uno se ve el fragmento |
| Cotización de pedidos | Recibo con productos, subtotal, envío, total y ciudad. Envío gratis desde $150.000 |
| Validación del pedido | Producto inexistente o agotado, cantidad fuera de 1 a 50 y ciudad sin cobertura |
| Conversación con contexto | Se envían los últimos 6 mensajes, así se puede completar una cotización en varios turnos |
| Preguntas fuera de tema | Se redirigen amablemente a los temas de la tienda |
| Tolerancia a fallos | Reintentos ante cuota agotada o servicio saturado; aviso amable sin que el chat se caiga |
| Modo demo (`MOCK=1`) | Respuestas fijas para mostrar la interfaz sin clave ni internet |
| Interfaz adaptable | Pantalla de bienvenida, preguntas de ejemplo y diseño para computador y móvil |
| Trazabilidad | La consola registra la pregunta, los archivos recuperados y las llamadas a la herramienta |
| Evaluación | 12 preguntas (datos, fuera de tema y trampa) exportadas a CSV para calificar |

## Arquitectura

Es **un solo programa**: el front (Streamlit) importa el backend como una librería y llama una única función. No hay servidor intermedio ni llamadas HTTP entre front y back.

```mermaid
flowchart LR
    U([Cliente]) --> F["Front · Streamlit<br/>frontend/app.py"]
    F -->|"responder(mensaje, historial)"| S["Servicio<br/>backend/service.py"]
    S -->|1. buscar| R["Recuperación<br/>rag.py"]
    R <--> C[("Chroma<br/>.chroma/")]
    S -->|2. generar| L["Cliente LLM<br/>llm.py + prompts.py"]
    L <-->|Interactions API| G{{Gemini}}
    L -->|3. cotizar| T["Herramienta<br/>tools.py"]
    T --> J[("catalogo.json<br/>tarifas_envio.json")]

    D[/"Documentos .md<br/>data/"/] -->|ingest.py| C
```

### Flujo de una pregunta

```mermaid
sequenceDiagram
    participant F as Front
    participant S as service.py
    participant R as rag.py
    participant G as Gemini
    participant T as tools.py

    F->>S: responder(mensaje, historial)
    S->>R: retrieve(mensaje)
    R-->>S: 4 fragmentos más parecidos
    S->>G: instrucciones + catálogo + historial + fragmentos + pregunta
    opt Pide un total o costo de envío
        G->>T: cotizar_pedido(items, ciudad)
        T-->>G: subtotal, envío y total (o error)
    end
    G-->>S: respuesta en texto
    S-->>F: {answer, sources, order, error}
```

### Componentes

| Etapa | Archivo | Qué hace |
|---|---|---|
| Ingesta | `backend/ingest.py` | Parte los documentos por encabezados (unos 800 caracteres, 80 de solapamiento), calcula los embeddings y los guarda en Chroma. Es idempotente |
| Recuperación | `backend/rag.py` | Convierte la pregunta en vector y trae los fragmentos más cercanos por similitud coseno |
| Prompt | `backend/prompts.py` | Reglas del asistente; los fragmentos van delimitados en `<contexto>` |
| Generación | `backend/llm.py` | Llama a Gemini, atiende hasta 3 rondas de herramienta y reintenta 2 veces ante errores 429 o 503 |
| Herramienta | `backend/tools.py` | Valida el pedido y calcula subtotal, envío y total |
| Orquestación | `backend/service.py` | Función pública `responder`; nunca lanza excepciones al front |
| Demo | `backend/mock.py` | Respuestas falsas para `MOCK=1` |
| Interfaz | `frontend/` | `app.py` (lógica de pantalla), `vistas.py` (bloques HTML) y `estilos.css` |

### Contrato entre front y back

```python
responder(mensaje: str, historial: list[dict]) -> {
    "answer": str,
    "sources": [{"doc": "politicas.md", "snippet": "hasta 200 caracteres"}],
    "order": None | {"city", "items": [{"id", "name", "qty", "price_cop"}],
                     "subtotal_cop", "shipping_cop", "total_cop"},
    "error": None | "llm_unavailable" | "index_missing",
}
```

### Decisiones de diseño

- **RAG en vez de meter todo en el prompt:** solo viajan los fragmentos relevantes y cada respuesta se puede rastrear a su archivo.
- **Function calling para el dinero:** los modelos de lenguaje pueden equivocarse al sumar; el total sale siempre de código probado.
- **Embeddings locales:** `paraphrase-multilingual-MiniLM-L12-v2` funciona en español y no gasta cuota de API.
- **Catálogo en las instrucciones:** no se indexa; se envía como lista corta (id, nombre, precio y estado) para que el modelo identifique productos.
- **Sin LangChain ni LlamaIndex:** código directo, corto y explicable línea por línea.
- **Privacidad:** las llamadas usan `store=False`, así que la conversación no se guarda en el servicio de Google.

## Tecnologías

Python 3.10+ · Streamlit · Google Gemini (SDK `google-genai`) · sentence-transformers · ChromaDB · pytest

## Estructura del proyecto

```
├── backend/          # RAG, cliente de Gemini, herramienta y función responder()
├── frontend/         # Interfaz de Streamlit, estilos y logo (assets/)
├── data/             # Catálogo, tarifas, políticas, FAQ y fichas de producto
├── eval/             # Preguntas de evaluación y script que las corre
├── scripts/          # check_gemini.py
├── tests/            # Pruebas de la herramienta y consistencia de los datos
├── .streamlit/       # Tema visual y configuración del servidor
├── .vscode/          # Configuraciones para ejecutar con F5
├── .env.example      # Plantilla de variables de entorno
└── SPEC.md           # Especificación original del proyecto
```

## Datos de la tienda

Todos los datos son inventados.

| Archivo | Contenido | ¿Se indexa? |
|---|---|---|
| `data/catalogo.json` | 28 productos: café en grano, café molido, accesorios y kits | No (lo lee el código) |
| `data/tarifas_envio.json` | 10 ciudades, costos, plazos y umbral de envío gratis | No (lo lee el código) |
| `data/politicas.md` | Envíos, garantía, devoluciones y cancelaciones | Sí |
| `data/faq.md` | 15 preguntas frecuentes | Sí |
| `data/productos/*.md` | 15 fichas de producto | Sí |

## Instalación

Requisitos:

- Python 3.10 o superior
- Internet la primera vez (dependencias y modelo de embeddings) y para hablar con Gemini
- En Mac se recomienda chip Apple Silicon: PyTorch ya no publica versiones nuevas para Mac con Intel

Todos los comandos se corren desde la carpeta raíz. La instalación descarga PyTorch y puede tardar varios minutos.

### Windows (PowerShell)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
```

Si PowerShell no deja activar el entorno: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### Mac (Terminal)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Clave de Gemini

1. Entra a <https://aistudio.google.com/apikey> con una cuenta de Google.
2. Crea una clave ("Create API key") y cópiala.
3. Abre `.env` y complétalo:

```
GEMINI_API_KEY=tu_clave
GEMINI_MODEL=nombre_del_modelo
MOCK=0
TOP_K=4
```

| Variable | Para qué sirve |
|---|---|
| `GEMINI_API_KEY` | Clave de la API |
| `GEMINI_MODEL` | Modelo a usar; no hay ninguno fijo en el código |
| `MOCK` | `1` activa el modo demo |
| `TOP_K` | Cantidad de fragmentos que se recuperan |

4. Para saber qué escribir en `GEMINI_MODEL`, deja la clave puesta y corre el verificador: lista los modelos disponibles. Elige uno rápido (de la familia *Flash* o *Flash Lite*), ponlo en `.env` y vuelve a correrlo para probarlo.

```
python scripts/check_gemini.py
```

El archivo `.env` está en `.gitignore`: **no subas la clave al repositorio**.

### Primer arranque

```
python -m backend.ingest
streamlit run frontend/app.py
```

El chat se abre en <http://localhost:8501>.

## Uso

| Qué | Comando |
|---|---|
| Probar la clave y listar modelos | `python scripts/check_gemini.py` |
| Construir o reconstruir el índice | `python -m backend.ingest` |
| Abrir el chat | `streamlit run frontend/app.py` |
| Probar la recuperación en consola | `python -m backend.rag "¿Cuántos días tengo para devolver?"` |
| Correr las pruebas (sin red) | `pytest` |
| Correr la evaluación | `python eval/run_eval.py` |

Preguntas para probar:

- "Quiero 2 bolsas de Café Molido Montaña de 500 g para Medellín, ¿cuánto cuesta con envío?" → total $84.000
- "¿Puedo devolver un café si ya abrí la bolsa?" → respuesta con fuente
- "¿Tienen el Café Volcán Nevado de 1 kg?" → pregunta trampa, no existe
- "¿Quién ganó el último mundial?" → fuera de tema

### Desde VS Code

Con la instalación hecha, abre la carpeta del proyecto, ve a **Ejecutar y depurar** (`Ctrl+Shift+D`; en Mac `Cmd+Shift+D`), elige una configuración y presiona `F5`:

- **Chat (usa .env)**: abre el chat en el navegador.
- **Chat modo demo (MOCK, sin clave)**: igual, con respuestas fijas.
- **Reconstruir índice** y **Probar clave de Gemini**.

Se detiene con `Shift+F5`. Requiere las extensiones *Python* y *Python Debugger*, y el entorno virtual en `.venv`.

### Reconstruir el índice

Corre `python -m backend.ingest` la primera vez y **cada vez que cambies** `data/politicas.md`, `data/faq.md` o `data/productos/`. Borra la colección y la crea de nuevo en `.chroma/`. Después reinicia el chat.

Los cambios en `catalogo.json` y `tarifas_envio.json` no necesitan reindexar. Si cambias precios, ciudades o tarifas, actualiza también `politicas.md` y `faq.md`, y corre `pytest` para validar la consistencia.

### Modo demo sin clave ni internet

Pon `MOCK=1` en `.env` y reinicia el chat. Usa respuestas fijas según palabras clave ("cotiza", "devolución", "garantía", "error"...) y muestra la etiqueta "Modo demo (MOCK)". No necesita índice. La tipografía se descarga de Google Fonts; sin internet se usa la del sistema.

Para activarlo solo en una sesión: `$env:MOCK="1"` (PowerShell) o `MOCK=1 streamlit run frontend/app.py` (Mac).

## Pruebas y evaluación

`pytest` corre 15 pruebas sin red: los casos de `cotizar_pedido` y la consistencia de los datos (ids únicos, precios válidos, fichas y ciudades coherentes).

`eval/run_eval.py` pasa las 12 preguntas de `eval/preguntas.csv` por el asistente y escribe `eval/resultados.csv`:

| Tipo | Cantidad | Qué se comprueba |
|---|---|---|
| `datos` | 8 | Precios, envíos, garantía, devoluciones, molienda, disponibilidad y cotización |
| `fuera_de_tema` | 2 | Que redirija a los temas de la tienda |
| `trampa` | 2 | Que no invente un producto o una ciudad |

Luego el equipo:

1. Marca a mano la columna `correcta`, comparando con `respuesta_esperada`.
2. Pega las respuestas de un chat genérico en `respuesta_chat_generico` (se conservan si vuelves a correr el script; la columna `correcta` se vacía).

Entre preguntas espera 6 segundos por el límite de la capa gratuita; se cambia con `--pausa`. Cierra el CSV en Excel antes de volver a correrlo.

## Antes de la presentación

- Abre el chat unos **2 minutos antes**. Al abrirlo se cargan en segundo plano las librerías y el modelo (en Windows puede tardar 40 segundos o más); la consola muestra `Listo para responder.`
- Haz una pasada por las preguntas de ejemplo. Ten presente el límite diario de la capa gratuita.
- Deja visible la consola: muestra la pregunta, los archivos recuperados y las llamadas a la herramienta.
- Plan B sin internet: `MOCK=1`.

## Problemas comunes

| Síntoma | Solución |
|---|---|
| "Todavía no tengo cargados los documentos" | `python -m backend.ingest` |
| "No pude responder ahora" | Mira el detalle en la consola y corre `python scripts/check_gemini.py` |
| Error 429 | Se agotó la cuota: espera o cambia `GEMINI_MODEL` |
| `ModuleNotFoundError` | Activa el entorno virtual antes de correr los comandos |
| Cambié `.env` o el tema y no pasa nada | Detén Streamlit (Ctrl+C) y vuelve a abrirlo |

## Alcance y limitaciones

- No incluye pagos, cuentas de usuario, base de datos relacional, despliegue en la nube, voz, imágenes, memoria entre sesiones, streaming ni autenticación.
- Las fuentes mostradas son los fragmentos **recuperados** para la pregunta; no garantizan que cada frase salga de ellos.
- La búsqueda usa solo el mensaje actual: una pregunta muy corta de seguimiento puede recuperar fragmentos poco relacionados.
- La interfaz usa estilos propios que dependen de la estructura interna de Streamlit; revísala si se actualiza la librería.
- El servidor escucha solo en `localhost`.
