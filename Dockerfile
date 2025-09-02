# TradingAI Pro - MIRA Enhanced v2.0 - Dockerfile para Render
FROM node:18-bullseye-slim

# Instalar dependencias del sistema
RUN apt-get update && apt-get install -y \
    python3 \
    python3-pip \
    python3-venv \
    curl \
    wget \
    gnupg \
    software-properties-common \
    procps \
    && rm -rf /var/lib/apt/lists/*

# Instalar MongoDB
RUN wget -qO- https://www.mongodb.org/static/pgp/server-7.0.asc | apt-key add - \
    && echo "deb [ arch=amd64,arm64 ] https://repo.mongodb.org/apt/ubuntu jammy/mongodb-org/7.0 multiverse" | tee /etc/apt/sources.list.d/mongodb-org-7.0.list \
    && apt-get update \
    && apt-get install -y mongodb-org \
    && rm -rf /var/lib/apt/lists/*

# Crear directorio de trabajo
WORKDIR /app

# Crear directorio para MongoDB
RUN mkdir -p /var/lib/mongodb && \
    mkdir -p /var/log && \
    chown -R mongodb:mongodb /var/lib/mongodb

# Copiar archivos del proyecto
COPY . .

# Crear entorno virtual de Python
RUN python3 -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"

# Instalar dependencias de Python
RUN pip install --upgrade pip && \
    pip install -r backend/requirements.txt

# Instalar dependencias de Node.js
WORKDIR /app/frontend
RUN npm install -g yarn && yarn install --network-timeout 100000

# Construir frontend para producción
RUN yarn build

# Volver al directorio principal
WORKDIR /app

# Hacer ejecutable el script de inicio
RUN chmod +x start.sh

# Variables de entorno por defecto
ENV MONGO_URL="mongodb://localhost:27017"
ENV DB_NAME="tradingai"
ENV CORS_ORIGINS="*"
ENV PORT="8001"
ENV NODE_ENV="production"
ENV PYTHONPATH="/app/backend:/app"

# Exponer puertos
EXPOSE 8001

# Script de inicio para Render
CMD ["./start-render.sh"]