# Investigar.ai

Herramienta de investigación científica potenciada por IA.
**Stack:** FastAPI · PostgreSQL · Gemini (principal) · Groq (respaldo automático) · HTML/CSS/JS vanilla (sin build step)

---

## Funcionalidades

La app es una SPA con 7 pestañas, cada una respaldada por su propio prompt de sistema y su propio historial de sesión:

- **Chat** — conversación general con modos (general, sistemas, medicina, física, ciencias sociales).
- **Deep Search** — búsqueda y síntesis con grounding de Google Search (research, noticias, papers, comparativas).
- **Agente** — investigación autónoma multi-paso (estado del arte, vacíos de investigación, hipótesis, reporte).
- **ArXiv** — búsqueda de papers directamente contra la API pública de arXiv, con export a citas.
- **Citas** — generación y guardado de referencias en formato APA 7 e IEEE.
- **Hipótesis** — generación de hipótesis formales, variables e indicadores.
- **Redactar** — redacción académica con estilo APA/IEEE.

Todas las pestañas soportan adjuntar PDF (análisis directo con Gemini) y persisten sesión + mensajes en PostgreSQL.

---

## Estructura del proyecto

```
investigar-ai/
├── main.py                  ← Entry point FastAPI (CORS, routers, sirve el frontend como SPA)
├── requirements.txt
├── .env.example             ← Copia a .env y completa tus datos (ver SETUP_APIS.md)
├── start.sh                 ← Inicia todo con un comando (Linux/macOS/WSL)
├── start.bat / start.ps1    ← Equivalentes para Windows
│
├── backend/
│   ├── config.py            ← Settings desde .env (pydantic-settings)
│   ├── models.py            ← Modelos SQLAlchemy (Session, Message, Citation)
│   ├── db/
│   │   └── database.py      ← Engine async + get_db
│   └── routers/
│       ├── sessions.py      ← CRUD sesiones y mensajes
│       ├── citations.py     ← CRUD citas APA/IEEE
│       └── config.py        ← Endpoint /config → dice qué proveedores tienen clave (llm.py hace de proxy)
│
├── frontend/
│   ├── index.html           ← Layout de la SPA (7 pestañas)
│   ├── app.js                ← Toda la lógica: estado, llamadas a Gemini/Groq, ArXiv, citas
│   └── style.css             ← Estilos
│
└── scripts/
    └── setup_db.py          ← Crea las tablas en PostgreSQL
```

Para más detalle de arquitectura (patrón de proveedores LLM, flujo de datos, convenciones internas), ver [CLAUDE.md](CLAUDE.md).

---

## Arquitectura de alto nivel

```mermaid
flowchart LR
    U["Navegador<br/>HTML, CSS y JavaScript"] --> API["FastAPI<br/>sirve la SPA y la API"]
    API --> DB[("PostgreSQL")]
    API -->|"principal"| G["Gemini"]
    API -->|"respaldo"| Q["Groq"]
    API --> X["arXiv y Crossref"]
```

## Modelo entidad-relación

```mermaid
erDiagram
    citations {
        integer id PK
        integer user_id FK
        integer project_id FK
        text title
        text apa
        text ieee
        varchar arxiv_id
        datetime created_at
    }
    documents {
        integer id PK
        integer user_id FK
        integer project_id FK
        varchar name
        json pages
        integer words
        datetime created_at
    }
    messages {
        integer id PK
        integer session_id FK
        varchar role
        text content
        varchar provider
        datetime created_at
    }
    projects {
        integer id PK
        integer user_id FK
        varchar name
        datetime created_at
    }
    sessions {
        integer id PK
        integer user_id FK
        integer project_id FK
        varchar tab
        varchar title
        datetime created_at
        datetime updated_at
    }
    usage {
        integer user_id PK, FK
        date day PK
        integer count
    }
    users {
        integer id PK
        varchar username
        varchar password_hash
        boolean is_admin
        boolean active
        datetime last_login
        datetime created_at
    }
    projects |o--o{ citations : "project_id"
    projects |o--o{ documents : "project_id"
    projects |o--o{ sessions : "project_id"
    sessions ||--o{ messages : "session_id"
    users |o--o{ citations : "user_id"
    users |o--o{ sessions : "user_id"
    users ||--o{ documents : "user_id"
    users ||--o{ projects : "user_id"
    users ||--o{ usage : "user_id"
```

## Inicio rápido

### 1. Prerrequisitos
- Python 3.11+
- PostgreSQL corriendo localmente (o en la nube)

### 2. Configurar
```bash
cp .env.example .env
# Edita .env: DATABASE_URL, GEMINI_API_KEY y GROQ_API_KEY
```
Guía paso a paso para conseguir cada clave: [SETUP_APIS.md](SETUP_APIS.md).

### 3. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 4. Crear base de datos
```bash
python scripts/setup_db.py
```

### 5. Iniciar
```bash
./start.sh
# Windows: start.bat  o  start.ps1
# o directamente:
uvicorn main:app --host 127.0.0.1 --port 8080 --reload
```

Abre **http://localhost:8080** — las claves del `.env` se quedan en el servidor, que hace de intermediario con Gemini y Groq. Si no hay ninguna configurada, la app pide ingresarlas (quedan en `sessionStorage`).

---

## API Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/health` | Estado del servidor |
| GET | `/config` | Indica qué proveedores tienen clave configurada |
| POST | `/api/llm/gemini/{model}`, `/api/llm/groq` | Proxy hacia los modelos |
| POST | `/api/verify` | Verifica referencias en Crossref y arXiv |
| GET | `/api/sessions` | Listar sesiones (filtrable por `?tab=`) |
| POST | `/api/sessions` | Crear sesión |
| GET | `/api/sessions/{id}` | Obtener sesión con sus mensajes |
| PATCH | `/api/sessions/{id}` | Renombrar sesión |
| DELETE | `/api/sessions/{id}` | Eliminar sesión |
| POST | `/api/sessions/{id}/messages` | Agregar mensaje a una sesión |
| GET | `/api/sessions/{id}/messages` | Listar mensajes de una sesión |
| GET | `/api/citations` | Listar citas guardadas |
| POST | `/api/citations` | Guardar cita |
| DELETE | `/api/citations/{id}` | Eliminar una cita |
| DELETE | `/api/citations` | Eliminar todas las citas |

Documentación interactiva en **http://localhost:8080/docs**

---

## Variables de entorno

| Variable | Descripción |
|----------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://user:pass@host:5432/db` |
| `GEMINI_API_KEY` | Key de Google AI Studio (gratis en aistudio.google.com) |
| `GROQ_API_KEY` | Key de Groq, opcional (gratis en console.groq.com) |
| `SECRET_KEY` | Valor arbitrario, cambiar en producción |
| `APP_ENV` | `development` o `production` |
| `ALLOWED_ORIGINS` | Origins CORS separados por coma |

Detalle completo de cómo obtener y conectar cada una: [SETUP_APIS.md](SETUP_APIS.md).

## Seguridad

- El `.env` tiene prioridad sobre las variables del sistema.
- Solo se aceptan los dominios de `ALLOWED_HOSTS` (por defecto `localhost,127.0.0.1`); al desplegar hay que agregar el dominio.
- `/docs` está apagado (`EXPOSE_DOCS=true` lo activa; la política CSP puede impedir que Swagger cargue) y el SQL no se imprime (`SQL_ECHO=true`).
- Los scripts externos llevan `integrity`: al cambiar de versión hay que recalcularlo.
- Hay inicio de sesión. La primera cuenta se crea desde este equipo en el navegador; las demás (o un cambio de contraseña) con `python scripts/crear_usuario.py`.
- `start-red.bat` permite entrar desde el celular en la misma red (HTTP sin cifrar).
- Para publicar en internet hace falta HTTPS y agregar el dominio a `ALLOWED_HOSTS`.
- La primera cuenta es la administradora: en la pestaña **Usuarios** crea, desactiva y restablece cuentas. No puede leer conversaciones ajenas.

## Proyectos, documentos y operación

- **Proyectos:** agrupan conversaciones, citas y documentos, con instrucciones y archivos propios que la IA usa en Chat, Agente, Deep Search, Hipótesis, Redactar y Documentos (en esta última, solo las instrucciones: los archivos se marcan). Vista en tarjetas o tabla; se eligen en la barra superior.
- **Documentos:** sube varios PDF, Word o TXT y pregunta; cada dato indica su fuente y al pulsarla se ve el texto. Si no caben, se envían las partes más relacionadas por significado (vectores de Gemini; si no está disponible, por palabras). Los PDF escaneados de hasta 30 páginas se transcriben con Gemini (el archivo se envía a Google).
- **Exportar:** las conversaciones se descargan en Word.
- **Límite diario:** `DAILY_LIMIT` consultas por usuario (200).
- **Copias:** `python scripts/respaldo.py`; a diario con `programar_respaldo.ps1`; restaurar en una base vacía con `python scripts/restaurar.py archivo.json`.
- **Pruebas:** `pip install -r requirements-dev.txt` y `python -m pytest` (usan una base `*_test`).
- **Publicar con HTTPS:** ver [DESPLIEGUE.md](DESPLIEGUE.md).

## Con Docker

`start-docker.bat` (o `docker compose up -d --build`) levanta la app y su PostgreSQL en http://localhost:8080; `stop-docker.bat` la detiene sin borrar datos. Usa las claves de `.env`.

La base de Docker es **distinta** de la que usa `start.bat`. Para pasar los datos:

```
python scripts/respaldo.py
docker compose exec app python scripts/restaurar.py /respaldos/NOMBRE_DEL_ARCHIVO.json
```

La restauración exige una base vacía. Copias desde Docker: `docker compose exec app python scripts/respaldo.py`.
`docker compose down -v` **borra** la base de Docker.
