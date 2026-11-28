# Café Antioqueño · Asistente con RAG

Chat de atención al cliente para una tienda **ficticia** de café y accesorios. Responde solo con los documentos de la tienda, cita la fuente, cotiza pedidos con una herramienta (el modelo nunca suma) y admite cuando no tiene la información. Trabajo final de un curso de IA; todos los datos son inventados.

## Requisitos

- Python 3.10 o superior
- Internet la primera vez (dependencias y modelo de embeddings) y para hablar con Gemini
- En Mac se recomienda chip Apple Silicon: PyTorch ya no publica versiones nuevas para Mac con Intel

## Instalación

Todos los comandos se corren desde la carpeta raíz del proyecto. La instalación descarga PyTorch y puede tardar varios minutos.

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

## Clave de Gemini

1. Entra a <https://aistudio.google.com/apikey> con una cuenta de Google.
2. Crea una clave ("Create API key") y cópiala.
3. Abre `.env` y complétalo:

```
GEMINI_API_KEY=tu_clave
GEMINI_MODEL=nombre_del_modelo
MOCK=0
TOP_K=4
```

4. Para saber qué escribir en `GEMINI_MODEL`, deja la clave puesta y corre el verificador: lista los modelos disponibles. Elige uno rápido (de la familia *Flash*), ponlo en `.env` y vuelve a correrlo para probarlo.

```
python scripts/check_gemini.py
```

El archivo `.env` está en `.gitignore`: **no subas la clave al repositorio**.

## Uso

| Qué | Comando |
|---|---|
| Probar la clave y listar modelos | `python scripts/check_gemini.py` |
| Construir o reconstruir el índice | `python -m backend.ingest` |
| Abrir el chat | `streamlit run frontend/app.py` |
| Probar la recuperación en consola | `python -m backend.rag "¿Cuántos días tengo para devolver?"` |
| Correr las pruebas (sin red) | `pytest` |
| Correr la evaluación | `python eval/run_eval.py` |

### Desde VS Code

Con la instalación hecha, abre la carpeta del proyecto, ve a **Ejecutar y depurar** (`Ctrl+Shift+D`; en Mac `Cmd+Shift+D`), elige una configuración y presiona `F5`:

- **Chat (usa .env)**: abre el chat en el navegador.
- **Chat modo demo (MOCK, sin clave)**: igual, con respuestas fijas.
- **Reconstruir índice** y **Probar clave de Gemini**.

Se detiene con `Shift+F5`. Requiere las extensiones *Python* y *Python Debugger*, y el entorno virtual en `.venv`.

### Reconstruir el índice

Corre `python -m backend.ingest` la primera vez y **cada vez que cambies** `data/politicas.md`, `data/faq.md` o `data/productos/`. Borra la colección y la crea de nuevo en `.chroma/`. Después reinicia el chat.

Los cambios en `catalogo.json` y `tarifas_envio.json` no necesitan reindexar, porque los lee directamente el código. Si cambias precios, ciudades o tarifas, actualiza también `politicas.md` y `faq.md`, y corre `pytest` para validar la consistencia.

### Modo demo sin clave ni internet

Pon `MOCK=1` en `.env` y reinicia el chat. Usa respuestas fijas según palabras clave ("cotiza", "devolución", "garantía", "error"...) y muestra la etiqueta "Modo demo (MOCK)". No necesita índice.

Para activarlo solo en una sesión: `$env:MOCK="1"` (PowerShell) o `MOCK=1 streamlit run frontend/app.py` (Mac).

### Evaluación

`eval/run_eval.py` pasa las 12 preguntas de `eval/preguntas.csv` por el asistente y escribe `eval/resultados.csv`. Luego el equipo:

1. Marca a mano la columna `correcta`, comparando con `respuesta_esperada`.
2. Pega las respuestas de un chat genérico en `respuesta_chat_generico` (se conservan si vuelves a correr el script; la columna `correcta` se vacía).

Entre preguntas espera 6 segundos por el límite de la capa gratuita; se cambia con `--pausa`. Cierra el CSV en Excel antes de volver a correrlo.

## Cómo funciona

```
Pregunta ─▶ frontend/app.py ─▶ responder()  (backend/service.py)
                                  │
                                  ├─ rag.py: embeddings locales + Chroma ─▶ 4 fragmentos más parecidos
                                  ├─ llm.py: Gemini recibe instrucciones, historial, fragmentos y pregunta
                                  │     └─ si necesita un total, pide cotizar_pedido()  (tools.py)
                                  └─ devuelve {answer, sources, order, error}
```

1. **Ingesta** (`ingest.py`): parte los documentos por encabezados (máximo unos 800 caracteres, con 80 de solapamiento), calcula un vector por fragmento con `paraphrase-multilingual-MiniLM-L12-v2` y lo guarda en Chroma con distancia coseno.
2. **Recuperación** (`rag.py`): convierte la pregunta en vector y trae los fragmentos más cercanos.
3. **Generación** (`llm.py`, `prompts.py`): usa la Interactions API del SDK `google-genai`, sin guardar la conversación en Google (`store=False`). Envía los últimos 6 mensajes. Además de los fragmentos, las instrucciones incluyen la lista corta del catálogo (id, nombre, precio y disponibilidad) para que el modelo pueda identificar productos.
4. **Herramienta** (`tools.py`): valida productos, cantidades y ciudad, y calcula subtotal, envío y total. Máximo 3 rondas por pregunta.
5. **Errores**: reintenta 2 veces ante 429 o 503; si falla, el chat muestra un aviso y sigue funcionando.

## Antes de la presentación

- Abre el chat unos **2 minutos antes** y recarga la página una vez. Al abrirla se cargan en segundo plano las librerías y el modelo (en Windows puede tardar 40 segundos o más); la consola muestra `Listo para responder.`
- Haz una pasada por las 5 preguntas de ejemplo. Ten presente el límite diario de la capa gratuita.
- Deja visible la consola: muestra la pregunta, los archivos recuperados y las llamadas a la herramienta.
- Plan B sin internet: `MOCK=1`.

## Problemas comunes

| Síntoma | Solución |
|---|---|
| "Todavía no tengo cargados los documentos" | `python -m backend.ingest` |
| "No pude responder ahora" | Mira el detalle en la consola y corre `python scripts/check_gemini.py` |
| Error 429 | Se agotó la cuota: espera o cambia `GEMINI_MODEL` |
| `ModuleNotFoundError` | Activa el entorno virtual antes de correr los comandos |
| Cambié `.env` y no pasa nada | Detén Streamlit (Ctrl+C) y vuelve a abrirlo |
