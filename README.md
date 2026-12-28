# Investigar.ai

Asistente de investigación académica de la Universidad de Pamplona.

Proyecto del **Semillero de Investigación en Ingeniería de Sistemas (SIIS)**.

- **Grupo de investigación:** Ciencias Computacionales (CICOM)
- **Programa:** Ingeniería de Sistemas, Facultad de Ingenierías y Arquitectura
- **Director de la investigación:** William Mauricio Rojas Contreras
- **Director del grupo CICOM:** William Mauricio Rojas Contreras
- **Director del semillero:** José Orlando Maldonado Bautista

El nombre, el escudo y las imágenes de la Universidad de Pamplona pertenecen a la institución.

**Stack:** FastAPI · PostgreSQL · Gemini (principal) · Groq (respaldo automático) · HTML, CSS y JavaScript sin paso de compilación

---

## Funcionalidades

| Sección | Qué hace |
|---|---|
| **Inicio** | Resumen y actividad reciente |
| **Chat** | Conversación por áreas (general, sistemas, medicina, física, social), con PDF adjunto y búsqueda web |
| **Proyectos** | Agrupan conversaciones, citas y archivos, con instrucciones propias; vista en tarjetas o tabla |
| **Documentos** | Preguntas sobre varios PDF, Word o TXT, citando la fuente |
| **Deep Search** | Búsqueda web y síntesis; sin búsqueda web, sintetiza trabajos de arXiv y Crossref |
| **Agente** | Por etapas: planifica, busca (web y arXiv), redacta y verifica las referencias. Tres consultas por informe |
| **ArXiv** | Búsqueda de artículos y citas |
| **Hipótesis** y **Redactar** | Hipótesis formales y redacción APA/IEEE |
| **Citas** | APA 7 e IEEE, verificación en Crossref y arXiv |
| **Detector IA** | Estimación orientativa de texto generado y reescritura (no equivale a Turnitin) |
| **Usuarios** | Solo administrador: crear, desactivar y restablecer cuentas |

- **Ayuda:** tutorial paso a paso en la primera visita y preguntas frecuentes en el botón "?".
- Las respuestas aparecen a medida que llegan. Si Gemini falla o tarda más de 45 segundos, responde Groq, salvo con PDF adjunto, Web Search, que necesitan Gemini. La búsqueda web de la API de Gemini requiere facturación activa. Si Deep Search o el Agente no puede buscar en la web, siguen con fuentes académicas y lo avisan.
- **Proyectos:** sus instrucciones se usan en Chat, Agente, Deep Search, Hipótesis, Redactar y Documentos; sus archivos, en todas esas salvo Deep Search (en Documentos se marcan a mano).
- **Documentos:** si no caben completos, se envían las partes más relacionadas por significado (vectores de Gemini; si no está disponible, por palabras). Al pulsar una cita se ve el texto. Los PDF escaneados de hasta 30 páginas se transcriben con Gemini.
- **Exportar:** conversaciones, redacciones y citas a Word.
- **Límite:** `DAILY_LIMIT` consultas por usuario y día (200; el administrador no tiene límite).

> El contenido de las preguntas y de los archivos usados se envía a Google o a Groq.

---

## Inicio rápido

Primero crea tu `.env` a partir de `.env.example` con las claves ([SETUP_APIS.md](SETUP_APIS.md)). Hay dos formas de ejecutarlo y **cada una usa su propia base de datos**; elige una.

### Con Docker (no requiere instalar Python ni PostgreSQL)

```
start-docker.bat        # o: docker compose up -d --build
stop-docker.bat         # detiene sin borrar datos
```

`docker compose down -v` **borra** la base de Docker.

### Sin Docker

Requiere Python 3.11+ y PostgreSQL; ajusta `DATABASE_URL` en `.env`.

```bash
pip install -r requirements.txt
./start.sh              # Windows: start.bat o start.ps1
```

Abre **http://localhost:8080**. La primera cuenta se crea desde ese equipo, es la administradora y hereda el historial que ya hubiera.

---

## Copias de seguridad

Se guardan en `../respaldos`: la última de cada uno de los últimos 14 días y de 8 semanas. Contienen conversaciones y contraseñas cifradas: son privadas.

| Acción | Docker | Sin Docker |
|---|---|---|
| Copiar ahora | `.\respaldo.ps1` | `.\respaldo.ps1 -Local` |
| Copiar a diario (8 p. m.) | `.\programar_respaldo.ps1` | `.\programar_respaldo.ps1 -Local` |
| Restaurar en base vacía | `docker compose exec app python scripts/restaurar.py /respaldos/ARCHIVO.json` | `python scripts/restaurar.py ../respaldos/ARCHIVO.json` |

La copia diaria de Docker necesita Docker Desktop y la app en marcha a esa hora.

**En Linux,** antes del primer arranque: `mkdir -p ../respaldos && sudo chown 1000:1000 ../respaldos` (la aplicación corre sin privilegios).

**Si el administrador olvida su contraseña:** `docker compose exec app python scripts/crear_usuario.py` (sin Docker: `python scripts/crear_usuario.py`).

**Pasar datos de la base local a Docker:** `.\respaldo.ps1 -Local`, levanta Docker y restaura ese archivo **antes** de crear la cuenta.

---

## Arquitectura

```mermaid
flowchart LR
    U["Navegador<br/>HTML, CSS y JavaScript"] --> API["FastAPI<br/>sirve la SPA y la API"]
    API --> DB[("PostgreSQL")]
    API -->|"principal, vectores y OCR"| G["Gemini"]
    API -->|"respaldo"| Q["Groq"]
    API --> X["arXiv y Crossref"]
```

```mermaid
erDiagram
    users {
        integer id PK
        varchar username
        varchar password_hash
        boolean is_admin
        boolean active
        datetime last_login
        datetime created_at
    }
    projects {
        integer id PK
        integer user_id FK
        varchar name
        text instructions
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
    messages {
        integer id PK
        integer session_id FK
        varchar role
        text content
        varchar provider
        datetime created_at
    }
    documents {
        integer id PK
        integer user_id FK
        integer project_id FK
        varchar name
        json pages
        integer words
        json vectors
        datetime created_at
    }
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
    usage {
        integer user_id PK, FK
        date day PK
        integer count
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

Más detalle en [CLAUDE.md](CLAUDE.md).

## API

Todo, salvo `/health` y el inicio de sesión, exige haber entrado.

| Ruta | Para qué |
|---|---|
| `/health` | Estado del servidor |
| `/api/auth/{estado,registro,login,logout,clave}` | Cuenta y sesión |
| `/api/admin/usuarios` | Gestión de cuentas (administrador) |
| `/config` | Qué proveedores tienen clave (nunca la clave) |
| `/api/llm/gemini/{model}`, `/api/llm/groq` | Intermediario con los modelos |
| `/api/sessions`, `/api/sessions/{id}/messages` | Conversaciones y mensajes |
| `/api/projects` | Proyectos |
| `/api/documents`, `/api/documents/{context,pagina}` | Archivos, fragmentos relevantes y texto citado |
| `/api/citations` | Citas guardadas |
| `/api/verify`, `/api/arxiv` | Verificación y búsqueda de artículos |
| `/api/docs/{extract,export}` | Leer archivos y generar Word |

## Variables de entorno

| Variable | Descripción |
|---|---|
| `DATABASE_URL` | `postgresql+asyncpg://usuario:clave@host:5432/base` (Docker la define solo) |
| `GEMINI_API_KEY` | Google AI Studio |
| `GROQ_API_KEY` | Groq, opcional |
| `SECRET_KEY` | Firma las sesiones; con menos de 32 caracteres se genera una y se guarda en `.secret_key` |
| `ALLOWED_HOSTS` | Dominios aceptados (`localhost,127.0.0.1`) |
| `ALLOWED_ORIGINS` | Orígenes CORS |
| `DAILY_LIMIT` | Consultas por usuario y día; 0 = sin límite |
| `SQL_ECHO`, `EXPOSE_DOCS` | Depuración (apagadas) |

## Seguridad

- El `.env` tiene prioridad sobre las variables del sistema y nunca se sube al repositorio.
- Cerrar sesión la cierra en todos los dispositivos.
- El administrador puede dar o quitar ese rol a otras cuentas. Una contraseña restablecida es temporal: hay que cambiarla al ingresar.
- Las versiones de las dependencias indirectas están fijadas en `constraints.txt`.
- Cada usuario ve solo sus datos; la app no le muestra al administrador conversaciones ajenas, aunque puede restablecer contraseñas (y con eso entrar en una cuenta) y accede al servidor y a las copias.
- Las librerías de JavaScript se sirven desde `frontend/vendor`: Dependabot no las actualiza, hay que revisarlas a mano.
- `start-red.bat` permite entrar desde el celular en la misma red, **sin cifrar**: solo en redes de confianza.

## Pruebas y despliegue

```bash
pip install -r requirements-dev.txt
python -m pytest        # usa una base *_test
```

GitHub Actions corre las pruebas y levanta Docker en cada pull request y en `main`. No hay despliegue automático. Para publicar con HTTPS: [DESPLIEGUE.md](DESPLIEGUE.md).
