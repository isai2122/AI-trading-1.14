#!/bin/bash
set -e

echo "🚀 Iniciando TradingAI Pro - MIRA Enhanced v2.0 en Render..."

# Crear directorio MongoDB si no existe
mkdir -p /var/lib/mongodb
chown -R root:root /var/lib/mongodb 2>/dev/null || true

# Iniciar MongoDB en segundo plano
echo "📊 Iniciando MongoDB..."
mongod --dbpath /var/lib/mongodb --bind_ip 127.0.0.1 --port 27017 --fork --logpath /var/log/mongodb.log --quiet || true
sleep 3

# Configurar Python path
export PYTHONPATH="/opt/venv/lib/python3.9/site-packages:/app/backend:/app"
export PATH="/opt/venv/bin:$PATH"

# Verificar que MongoDB esté corriendo
if ! pgrep mongod > /dev/null; then
    echo "⚠️ MongoDB no se inició, intentando arranque manual..."
    mongod --dbpath /var/lib/mongodb --bind_ip 127.0.0.1 --port 27017 --fork --logpath /var/log/mongodb.log --nojournal --smallfiles || true
    sleep 5
fi

# Iniciar el backend
echo "🤖 Iniciando Backend en puerto $PORT..."
cd /app/backend

# Usar el puerto proporcionado por Render
exec python -m uvicorn enhanced_server:app --host 0.0.0.0 --port ${PORT:-8001}