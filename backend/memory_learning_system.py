"""
Sistema de Memoria y Aprendizaje Avanzado para TradingAI Pro
Sistema que aprende de cada predicción y mejora automáticamente
"""
import pandas as pd
import numpy as np
from sklearn.ensemble import RandomForestClassifier, GradientBoostingClassifier
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import accuracy_score
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
import joblib
import os
from collections import deque
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MemoryLearningSystem:
    """Sistema de memoria y aprendizaje que mejora automáticamente"""
    
    def __init__(self, db_client):
        self.db = db_client.tradingai
        self.model = None
        self.scaler = StandardScaler()
        self.is_trained = False
        
        # Memoria de predicciones
        self.memory = deque(maxlen=10000)  # Memoria extensa
        self.training_data = []
        self.labels = []
        
        # Estadísticas de aprendizaje
        self.stats = {
            'total_predictions': 0,
            'correct_predictions': 0,
            'accuracy': 0.0,
            'learning_samples': 0,
            'model_updates': 0,
            'last_training': None
        }
        
        # Configuración del modelo
        self.model = RandomForestClassifier(
            n_estimators=100,
            max_depth=10,
            min_samples_split=5,
            random_state=42,
            n_jobs=-1
        )
        
        logger.info("🧠 Sistema de Memoria y Aprendizaje inicializado")
    
    def extract_simple_features(self, technical_analysis: Dict) -> List[float]:
        """Extraer características simples pero efectivas"""
        features = []
        
        try:
            # RSI (indicador clave)
            rsi = technical_analysis.get('rsi', 50)
            features.append(rsi / 100.0)  # Normalizar 0-1
            
            # MACD
            macd = technical_analysis.get('macd', {})
            features.extend([
                macd.get('macd', 0) / 100.0,
                macd.get('signal', 0) / 100.0,
                macd.get('histogram', 0) / 100.0
            ])
            
            # Bollinger Bands position
            bollinger = technical_analysis.get('bollinger', {})
            features.append(bollinger.get('position', 0.5))
            
            # EMAs
            emas = technical_analysis.get('emas', {})
            features.extend([
                1.0 if emas.get('crossover', False) else 0.0,
                emas.get('slope_ema12', 0) / 1000.0,
                emas.get('slope_ema26', 0) / 1000.0
            ])
            
            # Volume analysis
            volume = technical_analysis.get('volume', {})
            features.extend([
                volume.get('volume_strength', 0) / 100.0,
                1.0 if volume.get('volume_trend', 0) > 0 else 0.0
            ])
            
            # Signals strength
            signals = technical_analysis.get('signals', {})
            features.extend([
                signals.get('strength', 0) / 100.0,
                signals.get('confidence', 0.5),
                len(signals.get('bullish_signals', [])) / 10.0,
                len(signals.get('bearish_signals', [])) / 10.0
            ])
            
            # Time features (útiles para patrones temporales)
            now = datetime.now()
            features.extend([
                now.hour / 24.0,
                now.weekday() / 7.0
            ])
            
            # Asegurar que tenemos exactamente 16 características
            while len(features) < 16:
                features.append(0.0)
            
            return features[:16]  # Limitar a 16 características
            
        except Exception as e:
            logger.error(f"Error extrayendo características: {e}")
            return [0.0] * 16  # Retornar características por defecto
    
    async def make_prediction(self, technical_analysis: Dict) -> Dict:
        """Hacer predicción usando el modelo entrenado"""
        try:
            features = self.extract_simple_features(technical_analysis)
            
            if not self.is_trained or self.model is None:
                # Si no está entrenado, usar heurísticas simples
                return self._heuristic_prediction(technical_analysis, features)
            
            # Usar modelo ML
            features_scaled = self.scaler.transform([features])
            prediction_proba = self.model.predict_proba(features_scaled)[0]
            prediction = self.model.predict(features_scaled)[0]
            
            # Calcular confianza
            confidence = max(prediction_proba)
            
            # Determinar tendencia
            trend = 'UP' if prediction == 1 else 'DOWN'
            
            # Crear respuesta
            result = {
                'prediction': trend,
                'confidence': confidence,
                'probability': {
                    'up': prediction_proba[1] if len(prediction_proba) > 1 else 0.5,
                    'down': prediction_proba[0] if len(prediction_proba) > 1 else 0.5
                },
                'reasoning': self._generate_reasoning(features, technical_analysis),
                'model_trained': self.is_trained,
                'features_used': len(features)
            }
            
            # Guardar en memoria para aprendizaje posterior
            self.memory.append({
                'features': features,
                'prediction': prediction,
                'confidence': confidence,
                'timestamp': datetime.utcnow(),
                'technical_analysis': technical_analysis
            })
            
            self.stats['total_predictions'] += 1
            
            return result
            
        except Exception as e:
            logger.error(f"Error en predicción ML: {e}")
            return self._heuristic_prediction(technical_analysis, [0.0] * 16)
    
    def _heuristic_prediction(self, technical_analysis: Dict, features: List[float]) -> Dict:
        """Predicción heurística cuando el modelo no está entrenado"""
        try:
            # Usar RSI como indicador principal
            rsi = technical_analysis.get('rsi', 50)
            
            # MACD
            macd = technical_analysis.get('macd', {})
            macd_bullish = macd.get('histogram', 0) > 0
            
            # Signals
            signals = technical_analysis.get('signals', {})
            signal_strength = signals.get('strength', 0)
            
            # Lógica heurística
            bullish_score = 0
            
            if rsi < 30:  # Sobreventa
                bullish_score += 2
            elif rsi > 70:  # Sobrecompra
                bullish_score -= 2
            elif 40 <= rsi <= 60:  # Zona neutral
                bullish_score += 1
            
            if macd_bullish:
                bullish_score += 1
            else:
                bullish_score -= 1
            
            if signal_strength > 0:
                bullish_score += 1
            else:
                bullish_score -= 1
            
            # Determinar predicción
            trend = 'UP' if bullish_score > 0 else 'DOWN'
            confidence = min(0.8, abs(bullish_score) * 0.15 + 0.5)
            
            prob_up = 0.6 if trend == 'UP' else 0.4
            prob_down = 1.0 - prob_up
            
            return {
                'prediction': trend,
                'confidence': confidence,
                'probability': {
                    'up': prob_up,
                    'down': prob_down
                },
                'reasoning': [
                    f"RSI: {rsi:.1f} ({'Sobreventa' if rsi < 30 else 'Sobrecompra' if rsi > 70 else 'Neutral'})",
                    f"MACD: {'Alcista' if macd_bullish else 'Bajista'}",
                    f"Señales: {signal_strength:.0f} fuerza",
                    "Usando análisis heurístico (modelo entrenándose)"
                ],
                'model_trained': False,
                'features_used': len(features)
            }
            
        except Exception as e:
            logger.error(f"Error en predicción heurística: {e}")
            return {
                'prediction': 'UP',
                'confidence': 0.5,
                'probability': {'up': 0.5, 'down': 0.5},
                'reasoning': ['Error en análisis, predicción neutral'],
                'model_trained': False,
                'features_used': 0
            }
    
    def _generate_reasoning(self, features: List[float], technical_analysis: Dict) -> List[str]:
        """Generar razonamiento basado en características"""
        reasoning = []
        
        try:
            rsi = technical_analysis.get('rsi', 50)
            if rsi < 30:
                reasoning.append(f"RSI en sobreventa ({rsi:.1f}) - Señal alcista")
            elif rsi > 70:
                reasoning.append(f"RSI en sobrecompra ({rsi:.1f}) - Señal bajista")
            
            macd = technical_analysis.get('macd', {})
            if macd.get('histogram', 0) > 0:
                reasoning.append("MACD histograma positivo - Momentum alcista")
            else:
                reasoning.append("MACD histograma negativo - Momentum bajista")
            
            signals = technical_analysis.get('signals', {})
            signal_strength = signals.get('strength', 0)
            if signal_strength > 50:
                reasoning.append(f"Señales alcistas fuertes ({signal_strength:.0f})")
            elif signal_strength < -50:
                reasoning.append(f"Señales bajistas fuertes ({abs(signal_strength):.0f})")
            
            if len(reasoning) == 0:
                reasoning.append("Análisis técnico neutral")
                
        except Exception as e:
            reasoning = ["Error generando razonamiento"]
        
        return reasoning
    
    async def learn_from_result(self, prediction_id: str, actual_result: bool):
        """Aprender del resultado real de una predicción"""
        try:
            # Encontrar la predicción en memoria
            if len(self.memory) == 0:
                return
            
            # Tomar la predicción más reciente para simplificar
            recent_prediction = self.memory[-1]
            
            # Agregar a datos de entrenamiento
            features = recent_prediction['features']
            predicted_trend = recent_prediction['prediction']
            
            # Convertir resultado a etiqueta (1 = UP exitoso, 0 = DOWN exitoso)
            label = 1 if actual_result and predicted_trend == 1 else 0
            if not actual_result and predicted_trend == 0:
                label = 1  # Predicción DOWN correcta
            
            self.training_data.append(features)
            self.labels.append(label)
            
            # Actualizar estadísticas
            if actual_result:
                self.stats['correct_predictions'] += 1
            
            self.stats['learning_samples'] += 1
            
            # Calcular precisión
            if self.stats['learning_samples'] > 0:
                self.stats['accuracy'] = self.stats['correct_predictions'] / self.stats['learning_samples']
            
            # Reentrenar modelo si tenemos suficientes datos
            if len(self.training_data) >= 50 and len(self.training_data) % 10 == 0:
                await self._retrain_model()
            
            logger.info(f"📚 Aprendizaje: {self.stats['learning_samples']} muestras, "
                       f"Precisión: {self.stats['accuracy']*100:.1f}%")
            
        except Exception as e:
            logger.error(f"Error en aprendizaje: {e}")
    
    async def _retrain_model(self):
        """Reentrenar el modelo con nuevos datos"""
        try:
            if len(self.training_data) < 20:
                return
            
            logger.info("🤖 Reentrenando modelo ML...")
            
            # Preparar datos
            X = np.array(self.training_data)
            y = np.array(self.labels)
            
            # Escalar características
            X_scaled = self.scaler.fit_transform(X)
            
            # Entrenar modelo
            self.model.fit(X_scaled, y)
            self.is_trained = True
            
            # Calcular precisión en entrenamiento
            predictions = self.model.predict(X_scaled)
            accuracy = accuracy_score(y, predictions)
            
            self.stats['model_updates'] += 1
            self.stats['last_training'] = datetime.utcnow()
            
            logger.info(f"✅ Modelo reentrenado - Precisión en entrenamiento: {accuracy*100:.1f}%")
            
        except Exception as e:
            logger.error(f"Error reentrenando modelo: {e}")
    
    async def get_comprehensive_stats(self) -> Dict:
        """Obtener estadísticas completas del sistema"""
        return {
            'system_status': {
                'is_trained': self.is_trained,
                'memory_size': len(self.memory),
                'training_samples': len(self.training_data),
                'progress_to_90_percent': min(100, self.stats['accuracy'] * 100),
                'last_training': self.stats['last_training'].isoformat() if self.stats['last_training'] else None
            },
            'prediction_stats': {
                'total_predictions': self.stats['total_predictions'],
                'correct_predictions': self.stats['correct_predictions'],
                'labeled_predictions': self.stats['learning_samples'],
                'recent_accuracy': self.stats['accuracy'],
                'model_updates': self.stats['model_updates']
            },
            'feature_importance': {
                'primary': [0.1] * 16  # Placeholder - en un modelo real esto sería dinámico
            }
        }

# Instancia global (será inicializada por el servidor)
memory_learning_system = None

async def initialize_memory_learning_system(db_client):
    """Inicializar sistema de memoria y aprendizaje"""
    global memory_learning_system
    try:
        memory_learning_system = MemoryLearningSystem(db_client)
        logger.info("✅ Sistema de Memoria y Aprendizaje inicializado")
        return memory_learning_system
    except Exception as e:
        logger.error(f"❌ Error inicializando sistema de aprendizaje: {e}")
        return None