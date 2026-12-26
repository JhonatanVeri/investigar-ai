# Configuración de APIs y variables de entorno

Esta guía explica cómo obtener cada credencial que necesita el proyecto y cómo conectarlas. **Nunca subas tu archivo `.env` real a GitHub** — el repositorio solo debe contener `.env.example` (una plantilla sin claves reales). `.env` ya está excluido en `.gitignore`.

## 1. Copiar la plantilla

```bash
cp .env.example .env
```

Luego editá `.env` con tus propios valores (este archivo nunca se commitea).

## 2. Google Gemini (proveedor principal)

1. Entrá a [Google AI Studio](https://aistudio.google.com/app/apikey).
2. Iniciá sesión con tu cuenta de Google.
3. Hacé clic en **"Create API key"**.
4. Copiá la clave generada (empieza con `AIzaSy...`).
5. Pegala en `.env`:
   ```
   GEMINI_API_KEY=AIzaSy_tu_clave_real
   ```

Es gratuita dentro de la cuota free tier de Google AI Studio.

## 3. Groq (proveedor de respaldo)

1. Entrá a [Groq Console](https://console.groq.com/keys).
2. Creá una cuenta o iniciá sesión.
3. Generá una nueva API key (empieza con `gsk_...`).
4. Pegala en `.env`:
   ```
   GROQ_API_KEY=gsk_tu_clave_real
   ```

Esta clave es opcional: si no la configurás, la app funciona solo con Gemini. Si la configurás, el sistema cae automáticamente a Groq cuando Gemini responde con error (por ejemplo, saturación 503).

## 4. Base de datos PostgreSQL

Necesitás una instancia de PostgreSQL accesible y el driver async (`asyncpg`, ya incluido en `requirements.txt`).

**Opción local:**
```
DATABASE_URL=postgresql+asyncpg://postgres:tu_password@localhost:5432/investigar_ai
```

**Opción en la nube** (cualquier proveedor que soporte PostgreSQL, por ejemplo Neon, Supabase o Railway): copiá la cadena de conexión que te den y agregale el prefijo `postgresql+asyncpg://` en vez de `postgresql://`.

Una vez configurada la variable, creá las tablas con:
```bash
python scripts/setup_db.py
```

## 5. Otras variables

| Variable | Para qué sirve |
|---|---|
| `SECRET_KEY` | Firma las sesiones. Con menos de 32 caracteres la app genera una y la guarda en `.secret_key`. |
| `APP_ENV` | `development` o `production`. Informativo, no cambia lógica crítica. |
| `ALLOWED_ORIGINS` | Dominios permitidos por CORS, separados por coma (ej: `https://tu-dominio.com`). Si lo dejás vacío, se abre a `*` (cualquier origen), lo cual **no es recomendable en producción**. |

## 6. Verificar que todo funciona

```bash
pip install -r requirements.txt
python scripts/setup_db.py
uvicorn main:app --host 127.0.0.1 --port 8080 --reload
```

Abrí `http://localhost:8080` y creá tu cuenta. Las claves del `.env` se quedan en el servidor. Si no configuraste ninguna, podés escribirlas en el menú de usuario → **Claves de IA** (se guardan solo en `sessionStorage` del navegador).

Con Docker (`docker compose up -d --build`) no hace falta configurar `DATABASE_URL`.

## 7. Si una clave se filtró

Si por error llegaste a subir una API key real a un commit:
1. Revocá/regenerá la clave inmediatamente desde la consola del proveedor (Google AI Studio o Groq Console) — no alcanza con borrarla del código, hay que invalidarla.
2. Generá una clave nueva y actualizá tu `.env` local.
3. Si el commit ya se subió a GitHub, considerá reescribir el historial (`git filter-repo` o similar) además de rotar la clave.
