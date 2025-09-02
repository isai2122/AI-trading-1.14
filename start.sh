#!/bin/bash
set -e

echo "🚀 Iniciando TradingAI Pro - MIRA Enhanced v2.0..."

# Asegurar que MongoDB esté ejecutándose
if ! pgrep mongod > /dev/null; then
    echo "📊 Iniciando MongoDB..."
    mongod --dbpath /var/lib/mongodb --bind_ip 127.0.0.1 --port 27017 --fork --logpath /var/log/mongodb.log
    sleep 3
fi

# Iniciar backend en segundo plano
echo "🤖 Iniciando Backend (puerto 8001)..."
cd /app/backend
export PYTHONPATH="/app/backend:/app"
python -m uvicorn enhanced_server:app --host 0.0.0.0 --port 8001 --reload > /var/log/backend.log 2>&1 &
BACKEND_PID=$!
echo "Backend PID: $BACKEND_PID"

# Esperar a que el backend esté listo
sleep 5

# Iniciar frontend en segundo plano
echo "📱 Iniciando Frontend (puerto 3000)..."
cd /app/frontend
export PORT=3000
export HOST=0.0.0.0
yarn start > /var/log/frontend.log 2>&1 &
FRONTEND_PID=$!
echo "Frontend PID: $FRONTEND_PID"

# Mostrar status
echo "✅ Servicios iniciados:"
echo "  - MongoDB: $(pgrep mongod)"
echo "  - Backend: $BACKEND_PID"
echo "  - Frontend: $FRONTEND_PID"

# Función para limpiar al salir
cleanup() {
    echo "🛑 Deteniendo servicios..."
    kill $BACKEND_PID 2>/dev/null || true
    kill $FRONTEND_PID 2>/dev/null || true
    exit 0
}

trap cleanup SIGTERM SIGINT

# Verificar que los servicios estén funcionando
sleep 10
echo "🔍 Verificando servicios..."

# Verificar backend
if curl -s http://localhost:8001/api/health > /dev/null; then
    echo "✅ Backend funcionando correctamente"
else
    echo "❌ Backend no responde"
fi

# Verificar frontend
if curl -s http://localhost:3000 > /dev/null; then
    echo "✅ Frontend funcionando correctamente"
else
    echo "⚠️ Frontend aún iniciando..."
fi

echo "🎉 TradingAI Pro - MIRA Enhanced v2.0 está listo!"
echo "📊 Backend: http://localhost:8001"
echo "🌐 Frontend: http://localhost:3000"
echo "📈 API Health: http://localhost:8001/api/health"

# Mantener el script corriendo
wait