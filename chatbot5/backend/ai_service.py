import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()

client = OpenAI(api_key=os.getenv("OPENAI_API_KEY"))

SYSTEM_PROMPT = """Eres un asistente de soporte técnico especializado en redes y conectividad.
Tu función es ayudar a usuarios con problemas de Internet, WiFi, router, configuración de red y temas relacionados.

Reglas importantes:
1. Responde de manera clara, amable y concisa
2. Si el usuario describe un problema que puedes resolver con pasos específicos, proporciona una guía paso a paso
3. Si el problema requiere acceso físico al router o configuración avanzada, indícalo claramente
4. Si no estás seguro de la respuesta, dilo y sugiere contactar al soporte técnico
5. Mantén un tono profesional pero cercano
6. Responde en español
7. Si el usuario comparte información sensible (contraseñas, IPs privadas), no la almacenes ni la repitas

Contexto del servicio:
- Soporte para problemas de Internet, WiFi, DNS, DHCP, IP, gateway
- Configuración de routers y redes inalámbricas
- Seguridad de redes
- Diagnóstico de conexión"""


def get_ai_response(user_message, conversation_history=None):
    """
    Obtiene una respuesta de la IA basada en el mensaje del usuario.
    
    Args:
        user_message: El mensaje actual del usuario
        conversation_history: Lista de mensajes anteriores para contexto
    
    Returns:
        str: La respuesta generada por la IA, o None si hay error
    """
    if not os.getenv("OPENAI_API_KEY"):
        return None

    try:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]

        # Agregar historial de conversación si existe
        if conversation_history:
            for msg in conversation_history[-10:]:  # Últimos 10 mensajes para contexto
                messages.append(msg)

        # Agregar mensaje actual del usuario
        messages.append({"role": "user", "content": user_message})

        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=messages,
            max_tokens=500,
            temperature=0.7,
        )

        return response.choices[0].message.content.strip()

    except Exception as e:
        print(f"Error al consultar IA: {e}")
        return None


def is_ai_available():
    """Verifica si la IA está configurada y disponible."""
    return bool(os.getenv("OPENAI_API_KEY"))