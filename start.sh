#!/bin/bash
# Inicia Investigar.ai en desarrollo
# Uso: ./start.sh

set -e
cd "$(dirname "$0")"

# Verificar .env
if [ ! -f .env ]; then
  echo "⚠️  No se encontró .env — copiando desde .env.example"
  cp .env.example .env
  echo "✏️  Edita .env con tus datos antes de continuar."
  exit 1
fi

# Instalar dependencias si no están
if ! python -m uvicorn --version &>/dev/null; then
  echo "📦 Instalando dependencias..."
  pip install -r requirements.txt
fi

# Crear tablas
echo "🗄️  Verificando base de datos..."
python scripts/setup_db.py

# Iniciar servidor
echo ""
echo "🚀 Iniciando Investigar.ai en http://localhost:8080"
echo "📖 Docs API en http://localhost:8080/docs"
echo ""
uvicorn main:app --host 127.0.0.1 --port 8080 --reload
