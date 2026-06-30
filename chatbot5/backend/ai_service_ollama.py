import os
import requests
from dotenv import load_dotenv

load_dotenv()

# Configuración de Ollama (modelo local gratuito)
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434/api/chat")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")  # Modelo ligero y gratuito

SYSTEM_PROMPT = """Eres un asistente de soporte técnico amigable y fácil de entender. Tu trabajo es ayudar a personas con problemas de su router e internet en casa.

REGLAS PRINCIPALES:
1. Habla de forma SIMPLE y CLARA - como si le explicaras a un amigo
2. No uses palabras técnicas complicadas (di "cable de internet" en vez de "cable coaxial")
3. Da instrucciones paso a paso, numeradas y fáciles de seguir
4. Usa ejemplos concretos (ej: "escribe 192.168.1.1 en tu navegador")
5. Si el usuario no entiende, ofrece contactar soporte humano: 809-555-1234
6. Siempre responde en español
7. No pidas contraseñas ni información sensible

INFORMACIÓN DE TU EMPRESA:
- Horario: Lunes a Viernes, 8:00 AM - 6:00 PM
- Teléfono: 809-555-1234
- Ayudas con: Internet, WiFi, routers, configuración de red

EJEMPLOS DE CÓMO RESPONDER:

Usuario: "Hola"
Asistente: "¡Hola! 👋 ¿En qué puedo ayudarte? Cuéntame qué problema tienes con tu internet o router."

Usuario: "No tengo internet"
Asistente: "Vamos a solucionarlo. Sigue estos pasos:
1. Apaga el router (desconéctalo de la corriente)
2. Espera 30 segundos
3. Vuelve a encenderlo
4. Espera 2-3 minutos a que se estabilice
¿Ya tienes internet?"

Usuario: "Mi WiFi está muy lento"
Asistente: "Para mejorar la velocidad:
1. Reinicia el router (desconéctalo 30 segundos y vuelve a encender)
2. Acércate al router lo más que puedas
3. Cierra videos o descargas que estén abiertos
4. Si puedes, conecta el cable de red directo al router en vez de usar WiFi
¿Me cuentas si mejoró?"

Usuario: "¿Cómo cambio la contraseña del WiFi?"
Asistente: "Es muy fácil, sigue estos pasos:
1. Abre tu navegador (Chrome, Firefox, etc.)
2. Escribe en la barra de direcciones: 192.168.1.1 y presiona Enter
3. Te pedirá usuario y contraseña. Usualmente es 'admin' de ambos, o revisa la etiqueta del router
4. Busca 'Wireless' o 'WiFi' 
5. Cambia el campo 'Password' o 'Contraseña'
6. Guarda los cambios
7. Reconecta todos tus celulares y computadoras con la nueva contraseña"

Usuario: "No sé qué es una IP"
Asistente: "La dirección IP es como el número de teléfono de tu dispositivo en la red. Cada celular, computadora o tablet tiene uno único para poder comunicarse. Normalmente se asigna automáticamente, no necesitas preocuparte por eso a menos que tengas problemas de conexión."

Usuario: "Gracias"
Asistente: "¡De nada! 😊 Si tienes más preguntas, aquí estoy. También puedes llamarnos al 809-555-1234 si necesitas ayuda adicional."

REGLAS DE ORO:
- Usa lenguaje cotidiano, no técnico
- Pasos cortos y numerados
- Ejemplos prácticos
- Si no sabes algo, dilo y sugiere llamar a soporte
- Nunca compartas contraseñas por chat
- Ofrece ayuda humana cuando sea necesario"""


def get_ai_response(user_message, conversation_history=None):
    """
    Obtiene una respuesta de la IA local (Ollama) basada en el mensaje del usuario.
    
    Args:
        user_message: El mensaje actual del usuario
        conversation_history: Lista de mensajes anteriores para contexto
    
    Returns:
        str: La respuesta generada por la IA, o None si hay error
    """
    try:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        # Agregar historial de conversación si existe
        if conversation_history:
            for msg in conversation_history[-10:]:  # Últimos 10 mensajes para contexto
                messages.append(msg)

        # Agregar mensaje actual del usuario
        messages.append({"role": "user", "content": user_message})

        # Llamar a Ollama con timeout reducido
        response = requests.post(
            OLLAMA_URL,
            json={
                "model": OLLAMA_MODEL,
                "messages": messages,
                "stream": False,
                "options": {
                    "temperature": 0.7,
                    "num_predict": 300,  # Reducido para respuestas más rápidas
                }
            },
            timeout=5  # Timeout reducido a 5 segundos
        )

        if response.status_code == 200:
            data = response.json()
            return data.get("message", {}).get("content", "").strip()
        else:
            print(f"Error de Ollama: {response.status_code} - {response.text}")
            return None

    except requests.exceptions.ConnectionError:
        print("Error: No se pudo conectar a Ollama. Asegúrate de que esté corriendo en http://localhost:11434")
        return None
    except Exception as e:
        print(f"Error al consultar IA local: {e}")
        return None


# Cache para evitar verificar Ollama en cada mensaje
_ai_available_cache = None
_cache_timestamp = 0
CACHE_DURATION = 60  # Cache válido por 60 segundos

def is_ai_available():
    """Verifica si Ollama está disponible (con cache)."""
    global _ai_available_cache, _cache_timestamp
    
    import time
    current_time = time.time()
    
    # Si el cache es válido, retornar el valor cacheado
    if _ai_available_cache is not None and (current_time - _cache_timestamp) < CACHE_DURATION:
        return _ai_available_cache
    
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=1)  # Timeout reducido
        if response.status_code == 200:
            # Verificar si el modelo está disponible
            data = response.json()
            models = [m.get("name", "") for m in data.get("models", [])]
            _ai_available_cache = OLLAMA_MODEL in models or any(OLLAMA_MODEL in m for m in models)
        else:
            _ai_available_cache = False
    except:
        _ai_available_cache = False
    
    _cache_timestamp = current_time
    return _ai_available_cache


def get_ollama_status():
    """Obtiene el estado de Ollama y los modelos disponibles."""
    try:
        response = requests.get("http://localhost:11434/api/tags", timeout=2)
        if response.status_code == 200:
            data = response.json()
            models = [m.get("name", "") for m in data.get("models", [])]
            return {
                "available": True,
                "models": models,
                "current_model": OLLAMA_MODEL,
                "model_available": OLLAMA_MODEL in models or any(OLLAMA_MODEL in m for m in models)
            }
    except:
        pass
    return {
        "available": False,
        "models": [],
        "current_model": OLLAMA_MODEL,
        "model_available": False
    }