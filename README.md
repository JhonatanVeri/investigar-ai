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
│       └── config.py        ← Endpoint /config → expone las API keys al frontend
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
uvicorn main:app --host 0.0.0.0 --port 8080 --reload
```

Abre **http://localhost:8080** — la UI carga automáticamente las keys desde el servidor. Si no hay ninguna key configurada en `.env`, la app te pide que las ingreses manualmente (quedan solo en el navegador, vía `sessionStorage`).

---

## API Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/health` | Estado del servidor |
| GET | `/config` | Expone las keys configuradas al frontend |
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
