FROM python:3.15-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .
# el código queda de solo lectura para la aplicación: solo escribe en sus carpetas de datos
RUN useradd --create-home app && mkdir /datos /respaldos && chown app /datos /respaldos
ENV PYTHONDONTWRITEBYTECODE=1
USER app
CMD ["sh", "-c", "uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080}"]
