# Publicar con HTTPS (Render)

No está probado en Render: revisa el primer despliegue con calma.

1. En Render: **New → Blueprint** y elige este repositorio (lee `render.yaml`).
2. Cuando lo pida, escribe `GEMINI_API_KEY`, `GROQ_API_KEY`, `ADMIN_USER` y `ADMIN_PASSWORD`
   (mínimo 10 caracteres). Nunca los guardes en el repositorio.
3. El primer arranque crea la cuenta administradora. Entra, cambia la contraseña y
   borra la variable `ADMIN_PASSWORD`.

El dominio `*.onrender.com` se acepta solo. Para un dominio propio, agrégalo a `ALLOWED_HOSTS`.

## Copias de seguridad
`python scripts/respaldo.py` desde un equipo con la `DATABASE_URL` externa de la base, o las
copias propias del proveedor según tu plan. En tu equipo, `programar_respaldo.ps1` la hace a diario.
