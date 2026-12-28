FROM python:3.15-slim@sha256:0f67aa500f18586fe4e9bb124c4431661e28e5254fddab76027fc8b8fc751b8a
WORKDIR /app
COPY requirements.txt constraints.txt ./
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# el código queda de solo lectura para la aplicación: solo escribe en sus carpetas de datos
RUN useradd --create-home app && mkdir /datos /respaldos && chown app /datos /respaldos
ENV PYTHONDONTWRITEBYTECODE=1
USER app
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}"]
