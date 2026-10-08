# Investigar.ai

Herramienta de investigación científica potenciada por IA.  
**Stack:** FastAPI · PostgreSQL · Gemini (principal) · Groq (respaldo) · HTML/CSS/JS vanilla

---

## Estructura del proyecto

```
investigar-ai/
├── main.py                  ← Entry point FastAPI
├── requirements.txt
├── .env.example             ← Copia a .env y completa tus datos
├── start.sh                 ← Inicia todo con un comando
│
├── backend/
│   ├── config.py            ← Settings desde .env
│   ├── models.py            ← Modelos SQLAlchemy (Session, Message, Citation)
│   ├── db/
│   │   └── database.py      ← Engine async + get_db
│   └── routers/
│       ├── sessions.py      ← CRUD sesiones y mensajes
│       ├── citations.py     ← CRUD citas APA/IEEE
│       └── config.py        ← Endpoint /config → keys al frontend
│
├── frontend/
│   └── index.html           ← App completa (UI + lógica)
│
└── scripts/
    └── setup_db.py          ← Crea tablas en PostgreSQL
```

---

## Inicio rápido

### 1. Prerrequisitos
- Python 3.11+
- PostgreSQL corriendo localmente (o en la nube)

### 2. Configurar
```bash
cp .env.example .env
# Edita .env: pon tu DATABASE_URL, GEMINI_API_KEY y GROQ_API_KEY
```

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
# o directamente:
uvicorn main:app --host 0.0.0.0 --port 8080 --reload
```

Abre **http://localhost:8080** — la UI carga automáticamente las keys desde el servidor.

---

## API Endpoints

| Método | Ruta | Descripción |
|--------|------|-------------|
| GET | `/health` | Estado del servidor |
| GET | `/config` | Keys → frontend |
| GET | `/api/sessions` | Listar sesiones |
| POST | `/api/sessions` | Crear sesión |
| GET | `/api/sessions/{id}` | Obtener sesión con mensajes |
| PATCH | `/api/sessions/{id}` | Renombrar sesión |
| DELETE | `/api/sessions/{id}` | Eliminar sesión |
| POST | `/api/sessions/{id}/messages` | Agregar mensaje |
| GET | `/api/citations` | Listar citas |
| POST | `/api/citations` | Guardar cita |
| DELETE | `/api/citations/{id}` | Eliminar cita |

Documentación interactiva en **http://localhost:8080/docs**

---

## Variables de entorno

| Variable | Descripción |
|----------|-------------|
| `DATABASE_URL` | `postgresql+asyncpg://user:pass@host:5432/db` |
| `GEMINI_API_KEY` | Key de Google AI Studio (gratis en aistudio.google.com) |
| `GROQ_API_KEY` | Key de Groq (gratis en console.groq.com) |
| `APP_ENV` | `development` o `production` |
| `ALLOWED_ORIGINS` | Origins CORS separados por coma |
