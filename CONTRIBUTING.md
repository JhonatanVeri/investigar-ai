# Guía para colaboradores

Pasos para clonar el proyecto y empezar a trabajar en tu propia computadora.

## 1. Aceptar la invitación al repo

El repo es público, pero para subir ramas hace falta ser colaborador. Vas a recibir un email de GitHub (o una notificación en [github.com/JhonatanVeri/investigar-ai/invitations](https://github.com/JhonatanVeri/investigar-ai/invitations)) invitándote a colaborar. Aceptala antes de seguir.

## 2. Prerrequisitos en tu máquina

- [Git](https://git-scm.com/downloads)
- [Python 3.11+](https://www.python.org/downloads/)
- [PostgreSQL](https://www.postgresql.org/download/) corriendo localmente (cada colaborador usa su propia base de datos local, no una compartida)
- [GitHub CLI](https://cli.github.com/) (opcional, pero facilita el login y los PR)

## 3. Clonar el repositorio

```bash
git clone https://github.com/JhonatanVeri/investigar-ai.git
cd investigar-ai
```

Si Git te pide autenticarte, usá tu usuario de GitHub y un Personal Access Token como contraseña (o `gh auth login` si tenés GitHub CLI instalado).

## 4. Configurar tus variables de entorno

```bash
cp .env.example .env
```

Completá `.env` con **tus propias** credenciales (no se comparten, cada quien usa las suyas):
- Tu propio `DATABASE_URL` apuntando a tu PostgreSQL local.
- Tu propia `GEMINI_API_KEY` y `GROQ_API_KEY`.

El paso a paso para conseguir cada una está en [SETUP_APIS.md](SETUP_APIS.md). **Nunca subas tu `.env` a GitHub** — ya está en `.gitignore`.

## 5. Instalar dependencias y crear las tablas

```bash
pip install -r requirements.txt
python scripts/setup_db.py
```

## 6. Levantar el servidor

```bash
uvicorn main:app --host 127.0.0.1 --port 8080 --reload
# o: ./start.sh (Linux/macOS) · start.bat / start.ps1 (Windows)
```

Abrí `http://localhost:8080`. Si ves la UI y podés chatear, ya está todo conectado.

## 7. Flujo de trabajo con Git (ramas + Pull Request)

Nunca se trabaja directo sobre `main`. Para cada tarea o funcionalidad:

```bash
git checkout main
git pull                          # traer lo último antes de empezar
git checkout -b feature/nombre-corto   # ej: feature/export-pdf, fix/login-bug
```

Mientras trabajás, commiteá seguido con mensajes en formato [conventional commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `docs:`, `chore:`, etc.):

```bash
git add archivo1 archivo2
git commit -m "feat: add export to PDF button in Redactar tab"
```

Cuando termines la tarea, corré las pruebas (`pip install -r requirements-dev.txt` y `python -m pytest`) y subí la rama:

```bash
git push -u origin feature/nombre-corto
```

Y abrí un Pull Request hacia `main` desde GitHub (o con `gh pr create` si tenés la CLI). El otro repasa el PR antes de mergear — así ninguno pisa el trabajo del otro sin revisión.

Antes de empezar una tarea nueva, siempre traé los cambios más recientes:

```bash
git checkout main
git pull
```

## 8. Dónde mirar para entender el código

- [README.md](README.md) — qué hace la app y cómo levantarla.
- [CLAUDE.md](CLAUDE.md) — arquitectura interna: convenciones del proyecto y qué hace cada archivo.
- [SETUP_APIS.md](SETUP_APIS.md) — cómo conseguir y conectar cada API key.
