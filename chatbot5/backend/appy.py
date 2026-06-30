from pathlib import Path
import re
import json

from flask import Flask, jsonify, render_template, request
from ai_service_ollama import get_ai_response, is_ai_available
from database import db
from auth_service import auth_service


BASE_DIR = Path(__file__).resolve().parent.parent
SUPPORT_PHONE = "809-555-1234"
MAX_STEPS_BEFORE_ESCALATION = 3

app = Flask(
    __name__,
    template_folder=str(BASE_DIR / "templates"),
    static_folder=str(BASE_DIR / "static"),
)


estado = {}

QUICK_OPTIONS = [
    "Sin Internet",
    "Internet lento",
    "Red inalámbrica",
    "IP",
    "DHCP",
    "Gateway",
    "Cambiar clave WiFi",
    "Cambiar nombre WiFi",
    "Configurar router",
    "Dispositivos conectados",
    "Seguridad",
    "Reiniciar router",
    "Restablecer DNS",
    "Nueva consulta",
]

YES_WORDS = {"si", "sí", "solucionado", "se soluciono", "se solucionó", "funciono", "funcionó", "ya", "resuelto"}
NO_WORDS = {"no", "no funciona", "no funciono", "no funcionó", "no se soluciono", "no se solucionó", "sigue igual", "igual"}

# Estados del Módulo 1: Autogestión
ESTADO_AUTOGESTION = "autogestion"
ESTADO_VALIDANDO_IDENTIDAD = "validando_identidad"
ESTADO_TOKEN_ENVIADO = "token_enviado"
ESTADO_AUTENTICADO = "autenticado"

INTENTS = {
    # Intents específicos PRIMERO (frases largas y compuestas)
    "cambiar_wifi": [
        "cambiar clave wifi",
        "cambiar contraseña wifi",
        "cambiar clave wi fi",
        "cambiar clave wi-fi",
        "cambiar password wifi",
        "cambiar pass wifi",
        "olvidé mi contraseña",
        "olvide mi contraseña",
        "perdí la contraseña",
        "perdi la contraseña",
        "cambiar clave",
        "cambiar contraseña",
        "clave wifi",
        "contraseña",
        "cambiar password",
        "cambiar pass",
        "nueva contraseña",
        "nueva clave",
        "modificar contraseña",
        "modificar clave",
        "actualizar contraseña",
        "actualizar clave",
    ],
    "cambiar_nombre": [
        "cambiar nombre wifi",
        "cambiar nombre wi fi",
        "cambiar nombre wi-fi",
        "cambiar nombre de red",
        "modificar nombre wifi",
        "actualizar nombre wifi",
        "nuevo nombre wifi",
        "renombrar wifi",
        "cambiar nombre",
        "cambiar nombre",
        "ssid",
        "nombre de red",
        "modificar nombre",
        "actualizar nombre",
        "nuevo nombre",
        "renombrar red",
        "cambiar ssid",
        "modificar ssid",
    ],
    "configurar_router": [
        "configurar router",
        "configurar modem",
        "configurar módem",
        "entrar al router",
        "entrar al modem",
        "entrar al módem",
        "acceder al router",
        "acceder al modem",
        "acceder al módem",
        "192.168.1.1",
        "192.168.0.1",
        "10.0.0.1",
        "192.168.2.1",
        "19216811",
        "administrar router",
        "administrar modem",
        "panel del router",
        "configuración del router",
        "configuracion del router",
        "acceso al router",
    ],
    "dispositivos": [
        "dispositivos conectados",
        "quién está conectado",
        "quien esta conectado",
        "equipos conectados",
        "dispositivos en mi red",
        "dispositivos en mi wifi",
        "quién usa mi wifi",
        "quien usa mi wifi",
        "alguien se conectó",
        "alguien se conecto",
        "clientes conectados",
        "usuarios conectados",
        "dispositivos desconocidos",
        "dispositivos",
        "equipos conectados",
        "ver dispositivos",
        "lista de dispositivos",
        "ver equipos",
        "ver clientes",
        "bloquear dispositivo",
        "intrusos",
    ],
    "seguridad": [
        "seguridad wifi",
        "proteger wifi",
        "hackean wifi",
        "roban mi wifi",
        "intrusos en mi wifi",
        "intrusos en mi red",
        "vecino usa mi wifi",
        "vecino se conecta",
        "personas conectadas sin permiso",
        "clonar wifi",
        "hackear wifi",
        "romper contraseña",
        "contraseña débil",
        "contraseña debil",
        "seguridad",
        "proteger red",
        "roban wifi",
        "acceso no autorizado",
        "acceso ilegal",
        "wpa2",
        "wpa3",
        "cifrado",
        "encriptación",
        "encriptacion",
    ],
    "reiniciar_router": [
        "reiniciar router",
        "resetear router",
        "reinicio router",
        "reiniciar modem",
        "reiniciar módem",
        "reiniciar equipo",
        "apagar router",
        "encender router",
        "desconectar router",
        "conectar router",
        "reinicio de fábrica",
        "reinicio de fabrica",
        "restaurar router",
        "restablecer router",
        "reset router",
        "hard reset",
        "soft reset",
    ],
    "restablecer_dns": [
        "restablecer dns",
        "resetear dns",
        "reiniciar dns",
        "limpiar cache dns",
        "limpiar caché dns",
        "limpiar dns",
        "vaciar dns",
        "problema con dns",
        "error de dns",
        "dns no funciona",
        "no resuelve dns",
        "cambiar dns",
        "configurar dns",
        "dns lento",
        "dns no responde",
        "fallo de dns",
        "dns",
    ],
    # Intents más específicos de problemas
    "sin_internet": [
        "no tengo internet",
        "no hay conexión",
        "no hay conexion",
        "sin conexión",
        "sin conexion",
        "internet caído",
        "internet caido",
        "se cayó internet",
        "se cayo internet",
        "internet se fue",
        "no tengo servicio",
        "sin servicio",
        "no funciona internet",
        "internet no funciona",
        "no tengo red",
        "sin red",
        "no hay red",
        "no carga nada",
        "sin internet",
        "no tengo internet",
        "cayó internet",
        "cayo internet",
    ],
    "internet_lento": [
        "internet muy lento",
        "internet lento",
        "muy lento",
        "red lenta",
        "navegación lenta",
        "navegacion lenta",
        "videos se traban",
        "internet pesado",
        "muy pesado",
        "muy lenta",
        "lentitud",
        "va lento",
        "esta lento",
        "está lento",
        "carga lento",
        "se traba",
        "se congela",
        "se cuelga",
        "lag",
    ],
    "wifi": [
        "no aparece wifi",
        "no veo wifi",
        "no encuentro wifi",
        "wifi no aparece",
        "wifi no funciona",
        "problema con wifi",
        "problema con wi-fi",
        "no conecta wifi",
        "no se conecta wifi",
        "no tengo conexión wifi",
        "no tengo conexion wifi",
        "señal wifi",
        "señal wi-fi",
        "senal wifi",
        "senal wi-fi",
        "red wifi",
        "wifi",
        "wi fi",
        "wi-fi",
        "red inalámbrica",
        "red inalambrica",
        "inalámbrica",
        "inalambrica",
        "wireless",
        "wlan",
    ],
    "ip": [
        "no tengo ip",
        "problema de ip",
        "no obtengo ip",
        "no me da ip",
        "no asigna ip",
        "ip no funciona",
        "error de ip",
        "conflicto de ip",
        "ip duplicada",
        "configuración ip",
        "configuracion ip",
        "dirección ip",
        "direccion ip",
        "ipv4",
        "ip",
    ],
    "gateway": [
        "problema con gateway",
        "no tengo gateway",
        "gateway no funciona",
        "error de gateway",
        "default gateway",
        "puerta de enlace",
        "gateway",
        "ruta predeterminada",
    ],
    "dhcp": [
        "no me asigna ip",
        "no asigna ip",
        "dhcp no funciona",
        "problema con dhcp",
        "servidor dhcp",
        "no obtengo direccion ip",
        "no obtengo dirección ip",
        "no recibo ip",
        "ip automatica",
        "ip automática",
        "obtener ip automaticamente",
        "obtener ip automáticamente",
        "dhcp",
    ],
    # Intents del Módulo 1: Autogestión
    "autogestion": [
        "autogestion",
        "autogestión",
        "mi cuenta",
        "mi perfil",
        "gestionar cuenta",
        "gestionar perfil",
        "cambiar datos",
        "modificar datos",
        "mis datos",
    ],
    "validar_identidad": [
        "validar identidad",
        "validar telefono",
        "validar teléfono",
        "verificar telefono",
        "verificar teléfono",
        "iniciar sesion",
        "iniciar sesión",
        "acceder",
        "login",
        "entrar",
        "autenticar",
        "validar",
    ],
    "cambiar_password": [
        "cambiar password",
        "cambiar contraseña",
        "nueva contraseña",
        "olvide mi contraseña",
        "olvidé mi contraseña",
        "perdi mi contraseña",
        "perdí mi contraseña",
        "modificar password",
        "modificar contraseña",
        "actualizar password",
        "actualizar contraseña",
    ],
    "cambiar_ssid": [
        "cambiar nombre de red",
        "cambiar ssid",
        "modificar ssid",
        "cambiar nombre wifi",
        "cambiar nombre wi-fi",
        "renombrar wifi",
        "renombrar red",
        "nuevo nombre de red",
    ],
    "ver_dispositivos": [
        "ver dispositivos",
        "dispositivos conectados",
        "equipos conectados",
        "quien esta conectado",
        "quién está conectado",
        "dispositivos en mi red",
        "dispositivos en mi wifi",
        "lista de dispositivos",
        "ver equipos",
        "cuantos dispositivos",
        "cuántos dispositivos",
    ],
}

ISSUE_STEPS = {
    "sin_internet": {
        "title": "sin conexión a Internet",
        "steps": [
           "Paso 1: Verifica si el problema ocurre en todos tus dispositivos (celular, laptop, tablet, etc.). Si ninguno tiene acceso a Internet, apaga el router desconectándolo de la corriente eléctrica. Espera 30 segundos y vuelve a conectarlo. Luego espera unos minutos para que la conexión se restablezca.",
           "Paso 2: Revisa que todos los cables del router estén correctamente conectados. Verifica el cable de alimentación y el cable de Internet. Si encuentras algún cable flojo o desconectado, ajústalo correctamente y prueba nuevamente la conexión.",
           "Paso 3: Comprueba si el problema afecta solo al WiFi o también a los equipos conectados por cable. Si tienes Internet por cable pero no por WiFi, es posible que exista un problema con la señal inalámbrica. Si ningún dispositivo tiene acceso a Internet después de realizar las verificaciones anteriores, es probable que la falla provenga del servicio de tu proveedor de Internet.",
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+solucionar+sin+conexion+a+internet",
    },
    "internet_lento": {
        "title": "Internet muy lento",
        "steps": [
        "Paso 1: Reinicia el router. Desconéctalo de la corriente eléctrica, espera aproximadamente 30 segundos y vuelve a conectarlo. Luego espera entre 2 y 3 minutos hasta que todas las luces del router se estabilicen antes de volver a probar la conexión.",
        "Paso 2: Verifica si hay varios dispositivos utilizando el internet al mismo tiempo. Si es posible, pausa las descargas, cierra las plataformas de video en alta calidad (como YouTube o Netflix) y evita los juegos en línea mientras realizas la prueba de velocidad.",
        "Paso 3: Si el problema continúa, acércate al router para obtener una mejor señal WiFi. Si tu equipo tiene la opción, conéctalo mediante un cable de red o utiliza la red WiFi de 5 GHz, ya que suele ofrecer una conexión más rápida y estable cuando estás cerca del router.",
    
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+mejorar+internet+lento+wifi",
    },
    "wifi": {
        "title": "problema con el WiFi",
        "steps": [
        "Paso 1: Verifica si el nombre de tu red WiFi aparece en tu celular, laptop o computadora. Si la red aparece, selecciónala, elige la opción 'Olvidar red' si ya estaba guardada y vuelve a conectarte ingresando la contraseña correctamente.",
        "Paso 2: Si la red WiFi no aparece, reinicia el router. Desconéctalo de la corriente durante 30 segundos y vuelve a conectarlo. Espera entre 2 y 3 minutos hasta que todas las luces se estabilicen y luego revisa nuevamente si la red ya es visible.",
        "Paso 3: Intenta buscar la red WiFi desde otro dispositivo, como otro celular o una laptop. Si ningún dispositivo logra encontrar la red, es posible que la función WiFi del router esté desactivada o que el equipo presente una falla."
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+solucionar+problemas+de+wifi",
    },
    "ip": {
        "title": "problema con la dirección IP",
        "steps": [
        "Paso 1: Desconecta tu equipo de la red. Si estás conectado por WiFi, desactiva y vuelve a activar el WiFi. Si utilizas un cable de red, desconéctalo y vuelve a conectarlo para solicitar una nueva dirección IP.",
        "Paso 2: Reinicia el router. Desconéctalo de la corriente durante 30 segundos, vuelve a conectarlo y espera entre 2 y 3 minutos hasta que todas las luces del equipo se estabilicen. Esto permitirá que el router vuelva a asignar una dirección IP a tu dispositivo.",
        "Paso 3: Conéctate nuevamente a la red y verifica si ya tienes acceso a Internet. Si el problema continúa, es posible que la dirección IP no se haya renovado correctamente, por lo que será necesario contactar al área de soporte técnico."
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+renovar+direccion+ip+windows",
    },
    "gateway": {
        "title": "problema con la puerta de enlace",
        "steps": [
            "Paso 1: La puerta de enlace es la dirección de tu router (normalmente 192.168.1.1 o 192.168.0.1). Abre el navegador y escribe esa dirección para entrar al router.",
            "Paso 2: Si no puedes acceder, configura tu red para obtener IP automáticamente (en lugar de escribir números manualmente).",
            "Paso 3: Reinicia el router. Si sigue sin funcionar, puede que la dirección del router sea diferente.",
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+solucionar+puerta+de+enlace+predeterminada+no+disponible",
    },
    "dhcp": {
        "title": "problema para obtener IP automática",
        "steps": [
            "Paso 1: Asegúrate de que tu equipo esté configurado para obtener IP automáticamente (no escribas números manualmente).",
            "Paso 2: Desconecta y vuelve a conectar el WiFi o cable de red.",
            "Paso 3: Reinicia el router. Si ningún equipo puede conectarse, puede haber un problema con el router.",
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+activar+dhcp+en+windows",
    },
    "cambiar_wifi": {
        "title": "cambiar la contraseña del WiFi",
        "steps": [
            "Paso 1: Abre tu navegador y escribe 192.168.1.1 o 192.168.0.1 (esto abre el panel de control del router).",
            "Paso 2: Busca la sección que dice 'Wireless', 'WiFi' o 'Red inalámbrica'. Ahí puedes cambiar la contraseña.",
            "Paso 3: Guarda los cambios y reconecta todos tus celulares y computadoras con la nueva contraseña.",
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+cambiar+la+contrase%C3%B1a+del+wifi+router",
    },
    "cambiar_nombre": {
        "title": "cambiar el nombre del WiFi",
        "steps": [
            "Paso 1: Abre tu navegador y escribe 192.168.1.1 o 192.168.0.1 para entrar al router.",
            "Paso 2: Busca donde dice 'Nombre de red', 'SSID' o 'Network Name' y escribe el nombre que quieras.",
            "Paso 3: Guarda los cambios. Ahora tu red aparecerá con el nuevo nombre en todos los dispositivos.",
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+cambiar+el+nombre+del+wifi+ssid",
    },
    "dispositivos": {
        "title": "ver dispositivos conectados a mi WiFi",
        "steps": [
            "Paso 1: Entra al router escribiendo 192.168.1.1 en tu navegador. Busca 'Dispositivos conectados', 'Clientes' o 'Equipos conectados'.",
            "Paso 2: Revisa la lista. Si ves dispositivos desconocidos, puedes bloquearlos desde ahí mismo.",
            "Paso 3: Para mayor seguridad, cambia la contraseña del WiFi. Esto desconectará a todos los dispositivos y solo podrán conectarse quienes tengan la nueva clave.",
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+ver+dispositivos+conectados+al+wifi",
    },
    "seguridad": {
        "title": "proteger mi red WiFi",
        "steps": [
            "Paso 1: Asegúrate de que tu red tenga seguridad WPA2 o WPA3 (lo encuentras en la configuración del router). No uses redes abiertas (sin contraseña).",
            "Paso 2: Crea una contraseña segura: usa una combinación de letras, números y símbolos (ej: MiCasa2024!).",
            "Paso 3: Si crees que alguien se conectó sin permiso, cambia la contraseña inmediatamente. También puedes desactivar el botón WPS si no lo usas.",
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+proteger+mi+red+wifi+wpa2+wpa3",
    },
    "reiniciar_router": {
        "title": "reiniciar el router",
        "steps": [
            "Paso 1: Apaga el router o desconéctalo de la corriente eléctrica.",
            "Paso 2: Espera 30 segundos y vuelve a encenderlo.",
            "Paso 3: Espera 2-3 minutos a que el router se estabilice completamente. Luego prueba tu internet.",
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+reiniciar+un+router+correctamente",
    },
    "configurar_router": {
        "title": "acceder al panel del router",
        "steps": [
            "Paso 1: Abre cualquier navegador (Chrome, Firefox, etc.) y escribe en la barra de direcciones: 192.168.1.1 o 192.168.0.1",
            "Paso 2: Te pedirá usuario y contraseña. Usualmente es 'admin' de usuario y 'admin' de contraseña, o revisa la etiqueta del router.",
            "Paso 3: Si no abre, busca en tu computadora: Símbolo del sistema > escribe 'ipconfig' > busca donde dice 'Puerta de enlace predeterminada'.",
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+entrar+a+la+configuracion+del+router+192.168.1.",
    },
    "restablecer_dns": {
        "title": "restablecer la configuración DNS",
        "steps": [
            "Paso 1: Abre el Símbolo del sistema (CMD) como Administrador. Escribe: ipconfig /flushdns y presiona Enter. Esto limpiará la caché de DNS.",
            "Paso 2: Reinicia tu navegador completamente (ciérralo y vuelve a abrirlo). Si usas Chrome, también puedes escribir chrome://net-internals/#dns y hacer clic en 'Clear host cache'.",
            "Paso 3: Si el problema persiste, cambia los DNS manualmente: Ve a Configuración de red > Cambiar opciones del adaptador > Click derecho en tu red > Propiedades > Protocolo IPv4 > Usar estas direcciones DNS: 8.8.8.8 y 8.8.4.4 (son los DNS de Google).",
        ],
        "youtube_url": "https://www.youtube.com/results?search_query=como+limpiar+cache+dns+windows+ipconfig+flushdns",
    },
}
   
def normalizar(texto):
    texto = texto.lower().strip()
    texto = re.sub(r"[^\w\sáéíóúüñ]", "", texto)
    return re.sub(r"\s+", " ", texto)


def detectar_intent(message):
    message = normalizar(message)
    
    # Primera pasada: buscar coincidencias de frases de 2+ palabras (más específicas)
    mejor_match = None
    mejor_longitud = 0
    
    for intent, keywords in INTENTS.items():
        for keyword in keywords:
            normalized_keyword = normalizar(keyword)
            palabras_keyword = normalized_keyword.split()
            
            # Priorizar frases de 2+ palabras
            if len(palabras_keyword) >= 2:
                if re.search(r"\b" + re.escape(normalized_keyword) + r"\b", message):
                    if len(normalized_keyword) > mejor_longitud:
                        mejor_longitud = len(normalized_keyword)
                        mejor_match = intent
    
    # Si encontramos una frase específica, retornarla
    if mejor_match:
        return mejor_match
    
    # Segunda pasada: buscar coincidencias de palabras individuales
    for intent, keywords in INTENTS.items():
        for keyword in keywords:
            normalized_keyword = normalizar(keyword)
            palabras_keyword = normalized_keyword.split()
            
            # Solo buscar palabras individuales
            if len(palabras_keyword) == 1:
                if re.search(r"\b" + re.escape(normalized_keyword) + r"\b", message):
                    return intent
    
    return None


def obtener_usuario(user_data):
    if not isinstance(user_data, dict):
        return "anonimo"

    user_code = str(user_data.get("user_code") or "").strip()
    email = str(user_data.get("email") or "").strip()
    full_name = str(user_data.get("full_name") or "").strip()

    return user_code or email or full_name or "anonimo"


def reset_estado(usuario):
    estado[usuario] = {"state": "inicio", "topic": None, "step": 0, "misses": 0, "conversation_history": []}


def get_estado(usuario):
    if usuario not in estado or not isinstance(estado[usuario], dict):
        reset_estado(usuario)
    return estado[usuario]


def opciones_de_revision():
    return ["Se solucionó", "No se solucionó", "Nueva consulta"]


def respuesta_escalamiento(topic=None):
    tema = ISSUE_STEPS.get(topic, {}).get("title", "esta solicitud")
    return (
        f"Lo sentimos, no podemos ayudarte a resolver {tema} desde el asistente virtual. "
        f"Para continuar, comunícate con un personal de soporte al {SUPPORT_PHONE}. "
        "Ten a mano tu nombre, código o ID y una breve descripción del problema."
    )


def respuesta_paso(topic, step_index):
    flow = ISSUE_STEPS[topic]
    total = len(flow["steps"])
    step_number = step_index + 1
    # Remover "Paso X:" del inicio del texto si existe
    step_text = flow["steps"][step_index]
    if step_text.startswith("Paso "):
        parts = step_text.split(": ", 1)
        if len(parts) == 2:
            step_text = parts[1]
    
    response = (
        f"Caso: {flow['title']}.\n"
        f"Paso {step_number} de {total}: {step_text}\n\n"
    )
    
    # Agregar enlace de YouTube solo en el Paso 3
    if step_index == total - 1 and "youtube_url" in flow:
        response += f"📺 Video tutorial: {flow['youtube_url']}\n\n"
    
    response += (
        "¿Qué quieres hacer?\n"
        "• Se solucionó\n"
        "• No se solucionó\n"
        "• Nueva consulta"
    )
    
    return response


def iniciar_flujo(usuario, topic):
    session = get_estado(usuario)
    session.update({"state": "revisando", "topic": topic, "step": 0, "misses": 0})
    # Asegurar que el topic existe en ISSUE_STEPS
    if topic not in ISSUE_STEPS:
        return respuesta_escalamiento(topic)
    return respuesta_paso(topic, 0)


def mensaje_es_confirmacion_positiva(message):
    message = normalizar(message)
    return any(word in message for word in YES_WORDS) and "no" not in message


def mensaje_es_confirmacion_negativa(message):
    message = normalizar(message)
    return any(word in message for word in NO_WORDS)


def manejar_revision(usuario, message):
    session = get_estado(usuario)
    topic = session.get("topic")

    if mensaje_es_confirmacion_positiva(message):
        reset_estado(usuario)
        return "Excelente. Me alegra que se haya solucionado. Puedes iniciar otra consulta cuando lo necesites."

    # "No se solucionó" avanza al siguiente paso
    if mensaje_es_confirmacion_negativa(message):
        next_step = int(session.get("step", 0)) + 1
        if not topic or next_step >= min(len(ISSUE_STEPS[topic]["steps"]), MAX_STEPS_BEFORE_ESCALATION):
            reset_estado(usuario)
            return respuesta_escalamiento(topic)

        session["step"] = next_step
        return respuesta_paso(topic, next_step)

    session["misses"] = int(session.get("misses", 0)) + 1
    if session["misses"] >= 2:
        reset_estado(usuario)
        return respuesta_escalamiento(topic)

    return "Para continuar, elige: Se solucionó, Siguiente paso, No se solucionó, o Nueva consulta."


def chatbot_logic(usuario, message):
    # Conservamos el mensaje ORIGINAL (message) para no alterar contraseñas ni
    # nombres de red. Usamos message_norm solo para detectar intención/diagnóstico.
    message_norm = normalizar(message)
    session = get_estado(usuario)

    # Manejar estados de autogestión
    state = session.get("state")

    # El menu de autogestión y la validación de identidad comparten el mismo
    # manejador: el usuario escribe su teléfono o código de cliente.
    if state in (ESTADO_AUTOGESTION, ESTADO_VALIDANDO_IDENTIDAD):
        return manejar_validacion_identidad(usuario, message)

    if state == ESTADO_TOKEN_ENVIADO:
        return manejar_validacion_token(usuario, message)

    # El usuario autenticado y todos sus sub-flujos (cambio/confirmación de
    # contraseña y SSID) se gestionan desde el mismo manejador.
    if state in (ESTADO_AUTENTICADO, "cambiando_password", "confirmando_password",
                 "cambiando_ssid", "confirmando_ssid"):
        return manejar_autenticado(usuario, message)

    if state == "revisando":
        return manejar_revision(usuario, message_norm)

    intent = detectar_intent(message_norm)

    # Manejar intents de autogestión
    if intent == "autogestion":
        return iniciar_autogestion(usuario)
    
    if intent == "validar_identidad":
        return iniciar_validacion_identidad(usuario)
    
    if intent == "cambiar_password":
        return iniciar_cambio_password(usuario)
    
    if intent == "cambiar_ssid":
        return iniciar_cambio_ssid(usuario)
    
    if intent == "ver_dispositivos":
        return iniciar_ver_dispositivos(usuario)

    if intent in ISSUE_STEPS:
        return iniciar_flujo(usuario, intent)

    # Si no se detectó intención, intentar con IA
    if is_ai_available():
        # Obtener historial de conversación del usuario
        conversation_history = session.get("conversation_history", [])
        
        # Agregar mensaje actual del usuario al historial
        conversation_history.append({"role": "user", "content": message})
        
        # Obtener respuesta de la IA
        ai_response = get_ai_response(message, conversation_history)
        
        if ai_response:
            # Guardar respuesta de la IA en el historial
            conversation_history.append({"role": "assistant", "content": ai_response})
            session["conversation_history"] = conversation_history[-20:]  # Mantener últimos 20 mensajes
            return ai_response

    session["misses"] = int(session.get("misses", 0)) + 1
    if session["misses"] >= 2:
        reset_estado(usuario)
        return respuesta_escalamiento()

    return "No entendí bien tu problema. Elige una opción rápida o descríbelo con palabras como: sin Internet, red inalámbrica, DNS, DHCP, IP o router."


def opciones_para_usuario(usuario):
    session = get_estado(usuario)
    if session.get("state") == "revisando":
        return opciones_de_revision()
    
    # Si está autenticado, agregar opción de cerrar sesión
    if session.get("state") == ESTADO_AUTENTICADO:
        return QUICK_OPTIONS + ["Cerrar sesión"]
    
    return QUICK_OPTIONS


# ==================== FUNCIONES DEL MÓDULO 1: AUTOGESTIÓN ====================

def iniciar_autogestion(usuario):
    """Iniciar módulo de autogestión"""
    session = get_estado(usuario)
    session.update({
        "state": ESTADO_AUTOGESTION,
        "topic": None,
        "step": 0
    })
    
    return (
        "📱 Módulo de Autogestión\n\n"
        "Para acceder a tu cuenta y realizar cambios, necesito validar tu identidad.\n\n"
        "¿Cómo deseas validar?\n"
        "• Por teléfono (ej: 809-555-0001)\n"
        "• Por código de cliente (ej: CLI001)\n\n"
        "Escribe tu número de teléfono o código de cliente:"
    )


def iniciar_validacion_identidad(usuario):
    """Iniciar validación de identidad"""
    session = get_estado(usuario)
    session.update({
        "state": ESTADO_VALIDANDO_IDENTIDAD,
        "topic": None,
        "step": 0
    })
    
    return (
        "🔐 Validación de Identidad\n\n"
        "Por favor, escribe tu número de teléfono registrado.\n"
        "Ejemplo: 809-555-0001\n\n"
        "O escribe tu código de cliente (ej: CLI001):"
    )


def manejar_validacion_identidad(usuario, message):
    """Manejar el proceso de validación de identidad"""
    session = get_estado(usuario)
    
    # Intentar validar como teléfono
    resultado = auth_service.validar_telefono(message)
    
    if resultado['valido']:
        # Teléfono válido - crear token
        exito, mensaje = auth_service.crear_token_validacion(
            resultado['cliente_id'],
            tipo='email'
        )
        
        if exito:
            session.update({
                "state": ESTADO_TOKEN_ENVIADO,
                "cliente_id": resultado['cliente_id'],
                "cliente_nombre": resultado['nombre']
            })
            
            return (
                f"✅ {resultado['mensaje']}\n\n"
                f"📧 He enviado un código de verificación a tu correo electrónico.\n\n"
                f"Por favor, escribe el código de 8 caracteres que recibiste:"
            )
        else:
            return f"❌ Error al enviar código: {mensaje}\n\nIntenta de nuevo."
    
    # Intentar validar como código de cliente
    resultado_codigo = auth_service.validar_codigo_cliente(message)
    
    if resultado_codigo['valido']:
        # Código válido - crear token
        exito, mensaje = auth_service.crear_token_validacion(
            resultado_codigo['cliente_id'],
            tipo='email'
        )
        
        if exito:
            session.update({
                "state": ESTADO_TOKEN_ENVIADO,
                "cliente_id": resultado_codigo['cliente_id'],
                "cliente_nombre": resultado_codigo['nombre']
            })
            
            return (
                f"✅ {resultado_codigo['mensaje']}\n\n"
                f"📧 He enviado un código de verificación a tu correo electrónico.\n\n"
                f"Por favor, escribe el código de 8 caracteres que recibiste:"
            )
    
    # No se pudo validar
    auth_service.registrar_intento_fallido(message)
    
    return (
        f"❌ {resultado.get('error', 'No se pudo validar')}\n\n"
        "Intenta de nuevo con tu número de teléfono o código de cliente.\n"
        "Ejemplos: 809-555-0001 o CLI001"
    )


def manejar_validacion_token(usuario, message):
    """Manejar validación de token"""
    session = get_estado(usuario)
    
    # Validar token
    resultado = auth_service.validar_token(message.strip())
    
    if resultado['valido']:
        # Token válido - autenticado
        session.update({
            "state": ESTADO_AUTENTICADO,
            "cliente_id": resultado['cliente_id'],
            "cliente_nombre": resultado['nombre']
        })
        
        db.actualizar_ultimo_acceso(resultado['cliente_id'])
        
        return (
            f"✅ {resultado['mensaje']}\n\n"
            "¿Qué deseas hacer?\n\n"
            "1. 🔑 Cambiar contraseña WiFi\n"
            "2. 📡 Cambiar nombre de red (SSID)\n"
            "3. 📱 Ver dispositivos conectados\n"
            "4. ❌ Cerrar sesión"
        )
    else:
        return (
            f"❌ {resultado['error']}\n\n"
            "Intenta de nuevo con el código de 8 caracteres:"
        )


def manejar_autenticado(usuario, message):
    """Manejar usuario autenticado y sus sub-flujos (cambios y confirmaciones)."""
    session = get_estado(usuario)
    state = session.get("state")

    # Confirmación / ingreso de datos: se gestionan ANTES del menú principal
    if state == "confirmando_password":
        return procesar_confirmacion_password(usuario, message)
    if state == "confirmando_ssid":
        return procesar_confirmacion_ssid(usuario, message)
    if state == "cambiando_password":
        return procesar_cambio_password(usuario, message)
    if state == "cambiando_ssid":
        return procesar_cambio_ssid(usuario, message)

    # Menú principal (ESTADO_AUTENTICADO)
    message_norm = normalizar(message)
    
    # Opción 1: Cambiar contraseña WiFi
    if any(palabra in message_norm for palabra in ["1", "cambiar contraseña", "cambiar password", "clave wifi"]):
        session.update({"state": "cambiando_password", "step": 0})
        return (
            "🔑 Cambio de Contraseña WiFi\n\n"
            "Por favor, escribe la nueva contraseña para tu WiFi.\n\n"
            "Requisitos:\n"
            "• Mínimo 8 caracteres\n"
            "• Al menos una mayúscula (A-Z)\n"
            "• Al menos una minúscula (a-z)\n"
            "• Al menos un número (0-9)\n"
            "• Al menos un carácter especial (!@#$%^&*)\n\n"
            "Ejemplo: MiCasa2024!"
        )
    
    # Opción 2: Cambiar SSID
    if any(palabra in message_norm for palabra in ["2", "cambiar nombre", "cambiar ssid", "nombre de red"]):
        session.update({"state": "cambiando_ssid", "step": 0})
        return (
            "📡 Cambio de Nombre de Red (SSID)\n\n"
            "Por favor, escribe el nuevo nombre para tu red WiFi.\n\n"
            "Requisitos:\n"
            "• Máximo 32 caracteres\n"
            "• No puede estar vacío\n\n"
            "Ejemplo: MiRedCasa"
        )
    
    # Opción 3: Ver dispositivos
    if any(palabra in message_norm for palabra in ["3", "ver dispositivos", "dispositivos conectados", "equipos"]):
        return ver_dispositivos_conectados(usuario)
    
    # Opción 4: Cerrar sesión
    if any(palabra in message_norm for palabra in ["4", "cerrar sesion", "cerrar sesión", "salir", "logout"]):
        reset_estado(usuario)
        return (
            "👋 Sesión cerrada exitosamente.\n\n"
            "¿En qué más puedo ayudarte?\n\n"
            "Elige una opción o escribe tu consulta:"
        )
    
    # Opción no reconocida
    return (
        "No entendí tu selección. Por favor elige:\n\n"
        "1. 🔑 Cambiar contraseña WiFi\n"
        "2. 📡 Cambiar nombre de red (SSID)\n"
        "3. 📱 Ver dispositivos conectados\n"
        "4. ❌ Cerrar sesión"
    )


def _menu_autenticado():
    """Texto del menú que se muestra al usuario autenticado."""
    return (
        "\n\n¿Qué deseas hacer?\n\n"
        "1. 🔑 Cambiar contraseña WiFi\n"
        "2. 📡 Cambiar nombre de red (SSID)\n"
        "3. 📱 Ver dispositivos conectados\n"
        "4. ❌ Cerrar sesión"
    )


def procesar_confirmacion_password(usuario, message):
    """Confirmar o cancelar el cambio de contraseña WiFi."""
    session = get_estado(usuario)

    if mensaje_es_confirmacion_positiva(message):
        cliente_id = session.get("cliente_id")
        nueva_password = session.get("nueva_password")
        resultado = auth_service.cambiar_password_wifi(cliente_id, nueva_password)
        session.update({"state": ESTADO_AUTENTICADO, "nueva_password": None})
        if resultado.get("exito"):
            return f"✅ {resultado['mensaje']}" + _menu_autenticado()
        return "❌ " + resultado.get("error", "No se pudo cambiar la contraseña") + _menu_autenticado()

    # Cancelado
    session.update({"state": ESTADO_AUTENTICADO, "nueva_password": None})
    return "❌ Cambio de contraseña cancelado." + _menu_autenticado()


def procesar_confirmacion_ssid(usuario, message):
    """Confirmar o cancelar el cambio de nombre de red (SSID)."""
    session = get_estado(usuario)

    if mensaje_es_confirmacion_positiva(message):
        cliente_id = session.get("cliente_id")
        nuevo_ssid = session.get("nuevo_ssid")
        resultado = auth_service.cambiar_ssid(cliente_id, nuevo_ssid)
        session.update({"state": ESTADO_AUTENTICADO, "nuevo_ssid": None})
        if resultado.get("exito"):
            return f"✅ {resultado['mensaje']}" + _menu_autenticado()
        return "❌ " + resultado.get("error", "No se pudo cambiar el nombre de red") + _menu_autenticado()

    # Cancelado
    session.update({"state": ESTADO_AUTENTICADO, "nuevo_ssid": None})
    return "❌ Cambio de nombre de red cancelado." + _menu_autenticado()


def procesar_cambio_password(usuario, message):
    """Procesar cambio de contraseña WiFi"""
    session = get_estado(usuario)
    cliente_id = session.get("cliente_id")
    
    # Validar nueva contraseña
    validacion = auth_service._validar_complejidad_password(message)
    
    if not validacion['valido']:
        return (
            "❌ La contraseña no cumple con los requisitos:\n\n" +
            "\n".join([f"• {error}" for error in validacion['errores']]) +
            "\n\nPor favor, intenta de nuevo:"
        )
    
    # Confirmar cambio
    session.update({
        "state": "confirmando_password",
        "nueva_password": message
    })
    
    return (
        f"⚠️ ¿Confirmas cambiar la contraseña a: {'*' * len(message)}?\n\n"
        "Escribe 'Sí' para confirmar o 'No' para cancelar:"
    )


def procesar_cambio_ssid(usuario, message):
    """Procesar cambio de SSID"""
    session = get_estado(usuario)
    cliente_id = session.get("cliente_id")
    
    # Validar SSID
    validacion = auth_service._validar_ssid(message)
    
    if not validacion['valido']:
        return (
            "❌ El nombre de red no es válido:\n\n" +
            "\n".join([f"• {error}" for error in validacion['errores']]) +
            "\n\nPor favor, intenta de nuevo:"
        )
    
    # Confirmar cambio
    session.update({
        "state": "confirmando_ssid",
        "nuevo_ssid": message
    })
    
    return (
        f"⚠️ ¿Confirmas cambiar el nombre de la red a: '{message}'?\n\n"
        "Escribe 'Sí' para confirmar o 'No' para cancelar:"
    )


def ver_dispositivos_conectados(usuario):
    """Ver dispositivos conectados a la red"""
    session = get_estado(usuario)
    cliente_id = session.get("cliente_id")
    
    # Obtener dispositivos
    resultado = auth_service.obtener_dispositivos_conectados(cliente_id)
    
    if not resultado['exito']:
        return f"❌ Error al obtener dispositivos: {resultado['error']}"
    
    # Formatear respuesta
    respuesta = f"📱 Dispositivos Conectados\n\n"
    respuesta += f"Total: {resultado['total']} dispositivos\n\n"
    
    # Agrupar por tipo
    por_tipo = {}
    for disp in resultado['dispositivos']:
        tipo = disp['tipo']
        if tipo not in por_tipo:
            por_tipo[tipo] = []
        por_tipo[tipo].append(disp)
    
    # Mostrar por tipo
    for tipo, dispositivos in por_tipo.items():
        respuesta += f"\n{tipo.upper()}S:\n"
        for i, disp in enumerate(dispositivos, 1):
            respuesta += f"  {i}. {disp['nombre']}\n"
            respuesta += f"     IP: {disp['ip']}\n"
            respuesta += f"     MAC: {disp['mac']}\n"
    
    respuesta += "\n\n¿Deseas bloquear algún dispositivo?"
    
    return respuesta


def iniciar_cambio_password(usuario):
    """Iniciar cambio de contraseña (requiere autenticación previa)"""
    return (
        "🔐 Para cambiar la contraseña, primero debes validar tu identidad.\n\n"
        "Escribe tu número de teléfono o código de cliente:"
    )


def iniciar_cambio_ssid(usuario):
    """Iniciar cambio de SSID (requiere autenticación previa)"""
    return (
        "🔐 Para cambiar el nombre de la red, primero debes validar tu identidad.\n\n"
        "Escribe tu número de teléfono o código de cliente:"
    )


def iniciar_ver_dispositivos(usuario):
    """Iniciar consulta de dispositivos (requiere autenticación previa)"""
    return (
        "🔐 Para ver los dispositivos conectados, primero debes validar tu identidad.\n\n"
        "Escribe tu número de teléfono o código de cliente:"
    )


@app.get("/")
def index():
    return render_template("index_simple.html")


@app.get("/diagnostico")
def diagnostico():
    return render_template("diagnostico.html")


@app.post("/chat")
def chat():
    data = request.get_json(silent=True) or {}
    message = str(data.get("message") or "").strip()
    usuario = obtener_usuario(data.get("user_data"))

    if not message:
        return jsonify({"response": "Escribe una consulta para poder ayudarte.", "options": QUICK_OPTIONS})

    if normalizar(message) == "nueva consulta":
        reset_estado(usuario)
        return jsonify(
            {
                "response": "Nueva consulta iniciada. Elige el área del problema para comenzar.",
                "options": QUICK_OPTIONS,
            }
        )

    response = chatbot_logic(usuario, message)

    return jsonify({"response": response, "options": opciones_para_usuario(usuario)})


if __name__ == "__main__":
    app.run(debug=True, use_reloader=False, host="0.0.0.0", port=5000)
