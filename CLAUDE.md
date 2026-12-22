# CLAUDE.md

Este archivo guía a Claude Code (claude.ai/code) al trabajar con el código de este repositorio.

## Resumen del proyecto

`investigar-ai` ("Investigar.ai") es una herramienta de investigación científica potenciada por IA, construida con FastAPI (backend) y una única página en JS vanilla (frontend). Soporta múltiples proveedores de LLM (Google Gemini como principal, Groq como respaldo automático) y persiste sesiones/mensajes/citas en PostgreSQL. Los textos de la UI y los prompts de sistema están en español.

## Comandos

**Instalar dependencias:**
```bash
pip install -r requirements.txt
```

**Inicializar la base de datos (crea las tablas, se puede re-ejecutar sin problema):**
```bash
python scripts/setup_db.py
```

**Levantar el servidor de desarrollo:**
```bash
uvicorn main:app --host 127.0.0.1 --port 8080 --reload
```

O usar el launcher incluido, que además copia `.env.example` → `.env` en el primer uso y corre `setup_db.py` antes de iniciar uvicorn: `./start.sh` (Linux/macOS/WSL), `start.bat` o `start.ps1` (Windows).

**Documentación de la API (con el servidor corriendo):** `http://localhost:8080/docs`

Pruebas: `pip install -r requirements-dev.txt` y `python -m pytest` (usan una base `*_test`; corren en GitHub Actions). No hay linter.

## Configuración de entorno

Copia `.env.example` a `.env` y completa:

- `DATABASE_URL` — cadena de conexión async a PostgreSQL: `postgresql+asyncpg://user:pass@host:port/db`
- `GEMINI_API_KEY` — requerida (Google AI Studio)
- `GROQ_API_KEY` — proveedor de respaldo, opcional (consola de Groq)
- `ALLOWED_ORIGINS` — orígenes CORS separados por coma para producción (si se deja vacío, cae a `*`, lo que desactiva `allow_credentials`)

## Arquitectura

### Backend (FastAPI + SQLAlchemy async)

- **[main.py](main.py)** — Punto de entrada: inicializa FastAPI, registra el middleware CORS e incluye todos los routers. También sirve el propio frontend: monta `frontend/` en `/static` y define una ruta catch-all que devuelve `frontend/index.html` para cualquier path no reconocido (routing de SPA), salvo los que empiezan con `api/` o coinciden con `docs`/`redoc`/`openapi.json`/`health`/`config`, que devuelven 404 en vez de caer al shell de la SPA.
- **[backend/config.py](backend/config.py)** — `BaseSettings` de Pydantic lee la config desde `.env`. Las claves no salen del servidor: `/config` solo indica qué proveedores las tienen y `backend/routers/llm.py` hace de proxy (rechaza peticiones de otros orígenes). `verify.py` comprueba referencias en Crossref y arXiv.
- **[backend/db/database.py](backend/db/database.py)** — Crea el engine async de SQLAlchemy y el session factory. Las tablas se crean al arrancar vía `create_all` (best-effort; si falla la conexión a la DB al inicio solo se loguea una advertencia, no se cae la app).
- **[backend/models.py](backend/models.py)** — Además de usuarios, proyectos, documentos y consumo diario: `Session` (contenedor de la conversación, tiene una columna `tab` que la liga a una de las pestañas del frontend), `Message` (cada turno del chat, FK a Session, se borra en cascada con ella), `Citation` (referencias APA/IEEE guardadas, independiente de las sesiones).
- **[backend/routers/](backend/routers/)** — `sessions.py` (CRUD de sesiones + endpoints anidados de `/messages`), `citations.py` (CRUD de citas, incluye borrado masivo vía `DELETE /api/citations`), `config.py` (expone las API keys al frontend). Cada ruta de colección está registrada dos veces (con y sin slash final, la variante con slash marcada `include_in_schema=False`) para evitar sorpresas de redirect 307 según cómo se la llame.

### Frontend (SPA sin build step)

- **[frontend/index.html](frontend/index.html)** — Una página estática con 7 paneles de pestaña, alternados del lado del cliente vía `switchTab()`. Los ids internos de las pestañas están en español y no coinciden literalmente con las etiquetas del nav: `chat`, `deepsearch`, `agente` (Agente), `arxiv`, `citas` (Citas), `hipotesis` (Hipótesis), `redactar` (Redactar). Estos ids son las mismas strings usadas en `Session.tab`, las claves de `histories{}` y los sufijos de id del DOM (`tab-agente`, `input-agente`, `btn-agente`, …) — al tocar una pestaña, conviene buscar por su id en vez de asumir un nombre en inglés.
- **[frontend/app.js](frontend/app.js)** — Toda la lógica de la app en un solo archivo (~1100 líneas). Mantiene el estado global (`sessions`, `histories` por pestaña, `pdfData` por pestaña, `savedCitations`, proveedor/modelo activo), carga las API keys desde `/config` al iniciar (cae a `sessionStorage` si falla la request, y si ninguna de las dos da una key le pide al usuario que la ingrese vía un modal).

### Patrón de proveedores de LLM

El frontend llama a los LLM a través del proxy `/api/llm/*`, vía `callAI()` en `app.js`. Una clave escrita en el modal viaja al proxy en la cabecera `X-Api-Key`:
- **Gemini** (principal, `_callGemini`) — llamada REST a `generativelanguage.googleapis.com`. Soporta adjuntar PDFs inline (`inline_data` en base64, solo en el último turno de usuario) y grounding opcional con Google Search (`tools: [{ google_search: {} }]`), cuyos resultados vuelven en `groundingMetadata.groundingChunks` y se muestran en la UI como fuentes.
- **Groq** (respaldo, `_callGroq`) — endpoint de chat-completions compatible con OpenAI. Va rotando por `GROQ_MODELS` ante errores, empezando desde `groqModelIndex` (así un modelo que falló no es el primero en reintentarse la próxima vez).
- `callAI()` hace fallback automático: si Gemini está configurado y falla (p. ej. un 503 de "alta demanda") y hay una key de Groq disponible, reintenta de forma transparente en Groq y cambia `activeProvider` — el usuario ve un toast, no un error. No existe fallback automático en el sentido inverso.
- Los prompts de sistema por pestaña viven en el objeto `SP` de `app.js` (indexado por id de pestaña; `chat` y `deepsearch` tienen sub-modos). Cambiar el comportamiento/persona de una pestaña implica editar su entrada en `SP`, no código del backend.

### ArXiv y Citas

`searchArxiv()` consulta `/api/arxiv`, que reenvía a `export.arxiv.org` (arXiv no permite llamadas desde el navegador), y cachea los resultados parseados del lado del cliente en `arxivCache`, indexados por id de arXiv. Las citas en formato APA/IEEE se generan del lado del cliente a partir de esos metadatos cacheados (`formatAuthorAPA`/`formatAuthorIEEE`) y solo tocan el backend cuando el usuario guarda una cita explícitamente vía `/api/citations`.

### Flujo de datos

1. El frontend consulta `/config` al cargar para saber qué proveedores están disponibles.
2. Los mensajes van al proxy del backend, que añade la clave y los reenvía a Gemini o Groq sin guardarlos.
3. Una vez que el proveedor responde, el frontend persiste la sesión y ambos turnos en PostgreSQL vía `/api/sessions` (la sesión se crea recién al primer mensaje de la conversación, no antes).
4. Las citas se guardan/consultan vía `/api/citations`, independientemente de las tablas de sesiones/mensajes.

## Seguridad

- El `.env` tiene prioridad sobre las variables del sistema.
- Solo se aceptan los dominios de `ALLOWED_HOSTS` (por defecto `localhost,127.0.0.1`); al desplegar hay que agregar el dominio.
- `/docs` está apagado (`EXPOSE_DOCS=true` lo activa; la política CSP puede impedir que Swagger cargue) y el SQL no se imprime (`SQL_ECHO=true`).
- Los scripts externos llevan `integrity`: al cambiar de versión hay que recalcularlo.
- Hay inicio de sesión. La primera cuenta se crea desde este equipo en el navegador; las demás (o un cambio de contraseña) con `python scripts/crear_usuario.py`.
- `start-red.bat` permite entrar desde el celular en la misma red (HTTP sin cifrar).
- Para publicar en internet hace falta HTTPS y agregar el dominio a `ALLOWED_HOSTS`.
- La primera cuenta es la administradora: en la pestaña **Usuarios** crea, desactiva y restablece cuentas. No puede leer conversaciones ajenas.
