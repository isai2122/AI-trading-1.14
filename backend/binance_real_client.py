"""
Cliente para datos 100% REALES de Binance con fallback
Conexión directa a Binance API para datos reales de BTC/USDT
"""
import asyncio
import aiohttp
import websockets
import json
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Callable
from collections import deque
import time

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BinanceRealClient:
    """Cliente para datos 100% REALES de Binance"""
    
    def __init__(self):
        # URLs de Binance
        self.base_url = "https://api.binance.com"
        self.websocket_url = "wss://stream.binance.com:9443"
        
        # Estado de conexión
        self.is_connected = False
        self.callbacks = []
        self.websocket = None
        
        # Datos en tiempo real
        self.current_price = 0
        self.current_kline = None
        self.price_history = deque(maxlen=1000)
        self.volume_24h = 0
        self.price_change_24h = 0
        self.price_change_percent = 0
        
        # Control de WebSocket
        self.ws_task = None
        self.reconnect_attempts = 0
        self.max_reconnect_attempts = 5
        
    def add_callback(self, callback: Callable):
        """Agregar callback para datos en tiempo real"""
        self.callbacks.append(callback)
    
    async def get_current_price_http(self):
        """Obtener precio actual via HTTP API"""
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.base_url}/api/v3/ticker/price"
                params = {"symbol": "BTCUSDT"}
                
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        price = float(data['price'])
                        self.current_price = price
                        return price
                    else:
                        logger.error(f"❌ Error HTTP Binance: {response.status}")
                        return None
        except Exception as e:
            logger.error(f"❌ Error obteniendo precio HTTP: {e}")
            return None
    
    async def get_24h_ticker(self):
        """Obtener estadísticas 24h"""
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.base_url}/api/v3/ticker/24hr"
                params = {"symbol": "BTCUSDT"}
                
                async with session.get(url, params=params, timeout=10) as response:
                    if response.status == 200:
                        data = await response.json()
                        self.volume_24h = float(data['volume'])
                        self.price_change_24h = float(data['priceChangePercent'])
                        self.price_change_percent = float(data['priceChangePercent'])
                        return data
                    else:
                        logger.error(f"❌ Error 24h ticker: {response.status}")
                        return None
        except Exception as e:
            logger.error(f"❌ Error obteniendo ticker 24h: {e}")
            return None
    
    async def get_klines(self, interval="1m", limit=100):
        """Obtener datos de velas (klines) para gráficos"""
        try:
            async with aiohttp.ClientSession() as session:
                url = f"{self.base_url}/api/v3/klines"
                params = {
                    "symbol": "BTCUSDT",
                    "interval": interval,
                    "limit": limit
                }
                
                async with session.get(url, params=params, timeout=15) as response:
                    if response.status == 200:
                        data = await response.json()
                        klines = []
                        
                        for k in data:
                            kline = {
                                "time": int(k[0]) // 1000,  # Convertir a segundos
                                "open": float(k[1]),
                                "high": float(k[2]),
                                "low": float(k[3]),
                                "close": float(k[4]),
                                "volume": float(k[5]),
                                "timestamp": k[0]
                            }
                            klines.append(kline)
                        
                        # Actualizar precio actual con la última vela
                        if klines:
                            self.current_price = klines[-1]["close"]
                            self.current_kline = klines[-1]
                        
                        return klines
                    else:
                        logger.error(f"❌ Error obteniendo klines: {response.status}")
                        return []
        except Exception as e:
            logger.error(f"❌ Error obteniendo klines: {e}")
            return []
    
    async def websocket_connect(self):
        """Conectar WebSocket para datos en tiempo real"""
        try:
            # Stream de mini ticker para actualizaciones de precio
            stream = "btcusdt@miniTicker"
            ws_url = f"{self.websocket_url}/ws/{stream}"
            
            logger.info(f"🔌 Conectando WebSocket Binance: {ws_url}")
            
            async with websockets.connect(ws_url) as websocket:
                self.websocket = websocket
                self.is_connected = True
                self.reconnect_attempts = 0
                logger.info("✅ WebSocket Binance conectado")
                
                async for message in websocket:
                    try:
                        data = json.loads(message)
                        
                        # Actualizar datos en tiempo real
                        if 'c' in data:  # precio actual
                            price = float(data['c'])
                            old_price = self.current_price
                            self.current_price = price
                            
                            # Crear estructura de kline actualizada
                            self.current_kline = {
                                "time": int(time.time()),
                                "open": float(data.get('o', price)),
                                "high": float(data.get('h', price)),
                                "low": float(data.get('l', price)),
                                "close": price,
                                "volume": float(data.get('v', 0)),
                                "timestamp": str(int(time.time() * 1000))
                            }
                            
                            # Agregar a historial
                            self.price_history.append({
                                "price": price,
                                "timestamp": datetime.utcnow(),
                                "change": price - old_price if old_price > 0 else 0
                            })
                            
                            # Notificar callbacks
                            callback_data = {
                                "price": price,
                                "kline": self.current_kline,
                                "change_24h": self.price_change_24h,
                                "volume_24h": self.volume_24h,
                                "timestamp": datetime.utcnow().isoformat(),
                                "source": "binance_websocket"
                            }
                            
                            for callback in self.callbacks:
                                try:
                                    await callback(callback_data)
                                except Exception as e:
                                    logger.error(f"Error en callback: {e}")
                        
                    except json.JSONDecodeError as e:
                        logger.error(f"Error parsing WebSocket message: {e}")
                    except Exception as e:
                        logger.error(f"Error procesando mensaje WebSocket: {e}")
                        
        except websockets.exceptions.ConnectionClosed:
            logger.warning("🔌 WebSocket Binance desconectado")
            self.is_connected = False
        except Exception as e:
            logger.error(f"❌ Error WebSocket Binance: {e}")
            self.is_connected = False
            
    async def start(self):
        """Iniciar cliente"""
        logger.info("🚀 Iniciando cliente Binance REAL...")
        
        # Obtener datos iniciales via HTTP
        await self.get_current_price_http()
        await self.get_24h_ticker()
        await self.get_klines()
        
        # Iniciar WebSocket en background
        self.ws_task = asyncio.create_task(self.websocket_reconnect_loop())
        
        logger.info("✅ Cliente Binance REAL iniciado")
    
    async def websocket_reconnect_loop(self):
        """Loop de reconexión automática"""
        while self.reconnect_attempts < self.max_reconnect_attempts:
            try:
                await self.websocket_connect()
            except Exception as e:
                self.reconnect_attempts += 1
                wait_time = min(30, 2 ** self.reconnect_attempts)
                logger.warning(f"⚠️ Reintento WebSocket en {wait_time}s (intento {self.reconnect_attempts})")
                await asyncio.sleep(wait_time)
        
        logger.error("❌ Máximo de reintentos WebSocket alcanzado")
    
    async def stop(self):
        """Detener cliente"""
        logger.info("🛑 Deteniendo cliente Binance...")
        self.is_connected = False
        
        if self.ws_task:
            self.ws_task.cancel()
            try:
                await self.ws_task
            except asyncio.CancelledError:
                pass
        
        if self.websocket:
            await self.websocket.close()
            
        logger.info("✅ Cliente Binance detenido")
    
    def get_current_price(self):
        """Obtener precio actual"""
        return self.current_price
    
    def get_latest_kline(self):
        """Obtener última vela"""
        return self.current_kline
    
    def get_price_change_24h(self):
        """Obtener cambio de precio 24h"""
        return self.price_change_percent
    
    def get_volume_24h(self):
        """Obtener volumen 24h"""
        return self.volume_24h
    
    async def get_historical_klines_real(self, interval="1m", limit=500):
        """Obtener datos históricos para gráficos"""
        return await self.get_klines(interval, limit)

# Instancia global
binance_real_client = BinanceRealClient()