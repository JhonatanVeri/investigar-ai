# CLAUDE.md

Guía para Claude Code al trabajar con este repositorio. Funciones, ejecución, variables y API: [README.md](README.md).

`investigar-ai` es un asistente de investigación (FastAPI + SQLAlchemy async + PostgreSQL, y una SPA en JavaScript sin compilación). La interfaz y los prompts están en español.

## Comandos

```bash
pip install -r requirements-dev.txt
python -m pytest                      # base *_test; tests/conftest.py la crea
node tests/ui/prueba.mjs             # interfaz en Chrome o Edge, con la IA simulada
uvicorn main:app --host 127.0.0.1 --port 8080 --reload
docker compose up -d --build          # tras cambiar código: la imagen no se actualiza sola
```

No hay linter. CI: `.github/workflows/pruebas.yml` (pytest, `node --check`, la prueba de interfaz y arranque con Docker).

## Convenciones

- Rama + pull request hacia `main`; commits convencionales en inglés.
- Sin emojis en la interfaz: iconos con `icono('nombre')` o `<i data-i="nombre">` (`frontend/iconos.js`).
- Confirmaciones con `confirmar()` (`frontend/dialogo.js`), no `confirm()`.
- Al cambiar un `.js` o `.css`, subir su `?v=` en `index.html`.
- Todo dato de usuario se filtra por `user_id`; lo ajeno responde 404.
- No hay migraciones: las columnas nuevas se añaden con `ALTER TABLE ... IF NOT EXISTS` en `create_tables()`.

## Backend

- `main.py`: routers, cabeceras de seguridad (CSP), límite de tamaño, hosts permitidos y la SPA.
- `backend/config.py`: ajustes; `.env` gana a las variables del sistema.
- `backend/auth.py`: scrypt, cookie firmada, comprobación de origen, cuenta inicial por variables de entorno.
- `backend/ia.py`: vectores (`gemini-embedding-001`) y OCR. `backend/limite.py`: cuota diaria.
- `backend/routers/`: `llm` (intermediario con streaming), `documents` (archivos y selección de fragmentos), `projects`, `sessions`, `citations`, `auth`, `admin`, `docs` (leer PDF/Word, generar Word), `verify`, `arxiv`, `config`.

## Frontend

- `index.html`: paneles `tab-<id>`. Los ids (`chat`, `documentos`, `deepsearch`, `agente`, `arxiv`, `hipotesis`, `redactar`, `citas`, `detector`, `proyectos`, `usuarios`, `inicio`) son los mismos de `Session.tab`, `histories{}` y `input-<id>`.
- `app.js`: estado, `callAI()` (Gemini con respaldo en Groq), prompts en `SP`, instrucciones y archivos del proyecto en `contextoProyecto()`.
- `shell.js` menú e inicio (envuelve funciones de `app.js`); `proyectos.js` proyectos, documentos, citas pulsables y plantillas; `login.js` sesión y menú de usuario; `admin.js`, `detector.js`, `verificar.js`; `agente.js` etapas del agente; `ayuda.js` tutorial y preguntas frecuentes (si cambia una función de la app, actualizar sus textos).
- Cada pestaña conserva su propia conversación (`sesionPorPestana`).
