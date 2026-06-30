"""
Servicio de autenticación y validación de identidad
Módulo 1: Autogestión de Cuentas
"""

import re
import secrets
import smtplib
from datetime import datetime
from typing import Optional, Dict, Tuple
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from database import db


class AuthService:
    """Gestor de autenticación y validación de identidad"""
    
    MAX_INTENTOS_VALIDACION = 3
    TIEMPO_BLOQUEO_MINUTOS = 30
    LONGITUD_TOKEN = 32
    
    def __init__(self):
        self.db = db
    
    def validar_telefono(self, telefono: str) -> Dict:
        """
        Validar si un teléfono está registrado en el sistema
        
        Args:
            telefono: Número de teléfono a validar
            
        Returns:
            Dict con resultado de validación
        """
        # Normalizar teléfono
        telefono_normalizado = self._normalizar_telefono(telefono)
        
        # Validar formato
        if not self._validar_formato_telefono(telefono_normalizado):
            return {
                "valido": False,
                "error": "Formato de teléfono inválido. Use: 809-555-0001",
                "codigo_error": "formato_invalido"
            }
        
        # Buscar cliente en base de datos
        cliente = self.db.buscar_cliente_por_telefono(telefono_normalizado)
        
        if not cliente:
            return {
                "valido": False,
                "error": "Teléfono no registrado en el sistema",
                "codigo_error": "no_encontrado"
            }
        
        # Verificar si está bloqueado
        if self.db.esta_bloqueado(cliente['id']):
            return {
                "valido": False,
                "error": "Cuenta temporalmente bloqueada por múltiples intentos. Intente más tarde.",
                "codigo_error": "bloqueado"
            }
        
        # Verificar si está activo
        if not cliente['activo']:
            return {
                "valido": False,
                "error": "Cuenta inactiva. Contacte a soporte.",
                "codigo_error": "inactivo"
            }
        
        return {
            "valido": True,
            "cliente_id": cliente['id'],
            "nombre": cliente['nombre_completo'],
            "plan": cliente['plan_internet'],
            "mensaje": f"Identidad validada. Bienvenido/a {cliente['nombre_completo']}"
        }
    
    def validar_codigo_cliente(self, codigo: str) -> Dict:
        """
        Validar código de cliente como método alternativo
        
        Args:
            codigo: Código de cliente (ej: CLI001)
            
        Returns:
            Dict con resultado de validación
        """
        codigo_normalizado = codigo.strip().upper()
        
        cliente = self.db.buscar_cliente_por_codigo(codigo_normalizado)
        
        if not cliente:
            return {
                "valido": False,
                "error": "Código de cliente no encontrado",
                "codigo_error": "no_encontrado"
            }
        
        if not cliente['activo']:
            return {
                "valido": False,
                "error": "Cuenta inactiva. Contacte a soporte.",
                "codigo_error": "inactivo"
            }
        
        return {
            "valido": True,
            "cliente_id": cliente['id'],
            "nombre": cliente['nombre_completo'],
            "plan": cliente['plan_internet'],
            "mensaje": f"✅ Código validado. Bienvenido/a {cliente['nombre_completo']}"
        }
    
    def crear_token_validacion(self, cliente_id: int, 
                               tipo: str = 'sms') -> Tuple[bool, str]:
        """
        Crear token de validación temporal
        
        Args:
            cliente_id: ID del cliente
            tipo: Tipo de validación ('sms', 'email', 'pin')
            
        Returns:
            Tuple (exito, mensaje)
        """
        try:
            cliente = self.db.obtener_cliente(cliente_id)
            
            if not cliente:
                return False, "Cliente no encontrado"
            
            # Crear token
            token = self.db.crear_token_validacion(
                cliente_id=cliente_id,
                tipo=tipo,
                expiracion_minutos=10
            )
            
            # Enviar token por SMS o Email
            mensaje_token = f"Tu código de verificación es: {token[:8]}"
            
            if tipo == 'sms':
                mensaje_sms = f"""
                {mensaje_token}
                Válido por 10 minutos.
                """
                self._simular_envio_sms(cliente['telefono'], mensaje_sms)
                return True, f"Código enviado a {cliente['telefono']}"
            
            elif tipo == 'email' and cliente.get('email'):
                asunto = "Código de Verificación - Acceso a Autogestión"
                self._enviar_email(cliente['email'], asunto, mensaje_token)
                return True, f"Código enviado a {cliente['email']}"
            
            else:
                # Si no hay email, usar SMS como fallback
                mensaje_sms = f"""
                {mensaje_token}
                Válido por 10 minutos.
                """
                self._simular_envio_sms(cliente['telefono'], mensaje_sms)
                return True, f"Código enviado a {cliente['telefono']}"
            
        except Exception as e:
            return False, f"Error al crear token: {str(e)}"
    
    def validar_token(self, token_ingresado: str) -> Dict:
        """
        Validar token ingresado por el usuario
        
        Args:
            token_ingresado: Token ingresado por el usuario
            
        Returns:
            Dict con resultado de validación
        """
        # Buscar token en base de datos
        resultado = self.db.validar_token(token_ingresado)
        
        if not resultado:
            return {
                "valido": False,
                "error": "Token inválido o expirado",
                "codigo_error": "token_invalido"
            }
        
        # Token válido - retornar datos del cliente
        return {
            "valido": True,
            "cliente_id": resultado['cliente_id'],
            "nombre": resultado['nombre_completo'],
            "telefono": resultado['telefono'],
            "email": resultado['email'],
            "plan": resultado['plan_internet'],
            "datos_router": json.loads(resultado['datos_router']) if resultado['datos_router'] else {},
            "mensaje": f"✅ Token validado. Bienvenido/a {resultado['nombre_completo']}"
        }
    
    def registrar_intento_fallido(self, telefono: str):
        """
        Registrar intento fallido de validación
        
        Args:
            telefono: Teléfono del intento fallido
        """
        telefono_normalizado = self._normalizar_telefono(telefono)
        cliente = self.db.buscar_cliente_por_telefono(telefono_normalizado)
        
        if cliente:
            self.db.incrementar_intentos_validacion(cliente['id'])
            
            # Bloquear si excede intentos máximos
            if cliente['intentos_validacion'] >= self.MAX_INTENTOS_VALIDACION:
                self.db.bloquear_cliente(cliente['id'], self.TIEMPO_BLOQUEO_MINUTOS)
    
    def cambiar_password_wifi(self, cliente_id: int, nueva_password: str) -> Dict:
        """
        Cambiar contraseña del WiFi
        
        Args:
            cliente_id: ID del cliente
            nueva_password: Nueva contraseña
            
        Returns:
            Dict con resultado de la operación
        """
        # Validar complejidad de contraseña
        validacion = self._validar_complejidad_password(nueva_password)
        
        if not validacion['valido']:
            return {
                "exito": False,
                "error": "Contraseña no cumple con los requisitos",
                "detalles": validacion['errores']
            }
        
        try:
            # Obtener datos del cliente
            cliente = self.db.obtener_cliente(cliente_id)
            
            if not cliente:
                return {"exito": False, "error": "Cliente no encontrado"}
            
            # Obtener datos del router
            datos_router = json.loads(cliente['datos_router']) if cliente['datos_router'] else {}
            
            # Aquí iría la integración con MikroTik
            # Por ahora simulamos el cambio
            exito_mikrotik = self._simular_cambio_password_mikrotik(
                datos_router.get('ip'),
                nueva_password
            )
            
            if not exito_mikrotik['exito']:
                return {
                    "exito": False,
                    "error": f"Error en router: {exito_mikrotik['error']}"
                }
            
            # Registrar en historial
            self.db.registrar_cambio(
                cliente_id=cliente_id,
                tipo_cambio='password_wifi',
                valor_anterior={"password": "***"},
                valor_nuevo={"password": "***"},
                ip_router=datos_router.get('ip'),
                usuario_sistema='bot'
            )
            
            # Registrar en auditoría
            self.db.registrar_auditoria(
                cliente_id=cliente_id,
                operacion='cambiar_password_wifi',
                detalles={"router_ip": datos_router.get('ip')},
                exito=True,
                usuario_sistema='bot'
            )
            
            return {
                "exito": True,
                "mensaje": "✅ Contraseña de WiFi actualizada exitosamente",
                "fecha": datetime.now().isoformat()
            }
            
        except Exception as e:
            # Registrar error en auditoría
            self.db.registrar_auditoria(
                cliente_id=cliente_id,
                operacion='cambiar_password_wifi',
                detalles={"error": str(e)},
                exito=False,
                usuario_sistema='bot'
            )
            
            return {
                "exito": False,
                "error": f"Error al cambiar contraseña: {str(e)}"
            }
    
    def cambiar_ssid(self, cliente_id: int, nuevo_ssid: str) -> Dict:
        """
        Cambiar nombre de la red WiFi (SSID)
        
        Args:
            cliente_id: ID del cliente
            nuevo_ssid: Nuevo nombre de la red
            
        Returns:
            Dict con resultado de la operación
        """
        # Validar SSID
        validacion = self._validar_ssid(nuevo_ssid)
        
        if not validacion['valido']:
            return {
                "exito": False,
                "error": "Nombre de red inválido",
                "detalles": validacion['errores']
            }
        
        try:
            cliente = self.db.obtener_cliente(cliente_id)
            
            if not cliente:
                return {"exito": False, "error": "Cliente no encontrado"}
            
            datos_router = json.loads(cliente['datos_router']) if cliente['datos_router'] else {}
            
            # Aquí iría la integración con MikroTik
            exito_mikrotik = self._simular_cambio_ssid_mikrotik(
                datos_router.get('ip'),
                nuevo_ssid
            )
            
            if not exito_mikrotik['exito']:
                return {
                    "exito": False,
                    "error": f"Error en router: {exito_mikrotik['error']}"
                }
            
            # Registrar en historial
            self.db.registrar_cambio(
                cliente_id=cliente_id,
                tipo_cambio='ssid',
                valor_anterior={"ssid": "***"},
                valor_nuevo={"ssid": nuevo_ssid},
                ip_router=datos_router.get('ip'),
                usuario_sistema='bot'
            )
            
            # Registrar en auditoría
            self.db.registrar_auditoria(
                cliente_id=cliente_id,
                operacion='cambiar_ssid',
                detalles={"nuevo_ssid": nuevo_ssid, "router_ip": datos_router.get('ip')},
                exito=True,
                usuario_sistema='bot'
            )
            
            return {
                "exito": True,
                "mensaje": f"✅ Nombre de red cambiado a '{nuevo_ssid}'",
                "ssid": nuevo_ssid,
                "fecha": datetime.now().isoformat()
            }
            
        except Exception as e:
            self.db.registrar_auditoria(
                cliente_id=cliente_id,
                operacion='cambiar_ssid',
                detalles={"error": str(e)},
                exito=False,
                usuario_sistema='bot'
            )
            
            return {
                "exito": False,
                "error": f"Error al cambiar nombre de red: {str(e)}"
            }
    
    def obtener_dispositivos_conectados(self, cliente_id: int) -> Dict:
        """
        Obtener lista de dispositivos conectados a la red del cliente
        
        Args:
            cliente_id: ID del cliente
            
        Returns:
            Dict con lista de dispositivos
        """
        try:
            cliente = self.db.obtener_cliente(cliente_id)
            
            if not cliente:
                return {"exito": False, "error": "Cliente no encontrado"}
            
            datos_router = json.loads(cliente['datos_router']) if cliente['datos_router'] else {}
            
            # Aquí iría la consulta real a MikroTik
            dispositivos = self._simular_dispositivos_conectados()
            
            return {
                "exito": True,
                "total": len(dispositivos),
                "dispositivos": dispositivos,
                "cliente_nombre": cliente['nombre_completo']
            }
            
        except Exception as e:
            return {
                "exito": False,
                "error": f"Error al obtener dispositivos: {str(e)}"
            }
    
    # ==================== MÉTODOS PRIVADOS ====================
    
    def _normalizar_telefono(self, telefono: str) -> str:
        """Normalizar número de teléfono"""
        # Remover espacios, guiones, paréntesis
        telefono = re.sub(r'[\s\-\(\)]', '', telefono)
        
        # Si tiene el 1 al principio, removerlo para guardar sin él
        if telefono.startswith('1') and len(telefono) == 11:
            telefono = telefono[1:]
        
        # Formatear como 809-555-0001 (SIN el 1)
        if len(telefono) == 10:
            telefono = f"{telefono[0:3]}-{telefono[3:6]}-{telefono[6:]}"
        
        return telefono
    
    def _validar_formato_telefono(self, telefono: str) -> bool:
        """Validar formato de teléfono"""
        # Patrón para teléfonos de RD: 1-809-555-0001 o 809-555-0001
        patron = r'^1-\d{3}-\d{3}-\d{4}$|^\d{3}-\d{3}-\d{4}$'
        return bool(re.match(patron, telefono))
    
    def _validar_complejidad_password(self, password: str) -> Dict:
        """
        Validar complejidad de contraseña
        
        Requisitos:
        - Mínimo 8 caracteres
        - Al menos una mayúscula
        - Al menos una minúscula
        - Al menos un número
        - Al menos un carácter especial (!@#$%^&*)
        """
        errores = []
        
        if len(password) < 8:
            errores.append("Mínimo 8 caracteres")
        
        if not re.search(r'[A-Z]', password):
            errores.append("Al menos una letra mayúscula (A-Z)")
        
        if not re.search(r'[a-z]', password):
            errores.append("Al menos una letra minúscula (a-z)")
        
        if not re.search(r'[0-9]', password):
            errores.append("Al menos un número (0-9)")
        
        if not re.search(r'[!@#$%^&*()_+\-=\[\]{};\':"\\|,.<>\/?]', password):
            errores.append("Al menos un carácter especial (!@#$%^&*)")
        
        return {
            "valido": len(errores) == 0,
            "errores": errores
        }
    
    def _validar_ssid(self, ssid: str) -> Dict:
        """
        Validar nombre de red WiFi (SSID)
        
        Requisitos:
        - Máximo 32 caracteres (estándar 802.11)
        - Mínimo 1 carácter
        - No solo espacios
        - Sin caracteres de control
        """
        errores = []
        
        if not ssid or not ssid.strip():
            errores.append("El nombre no puede estar vacío")
        
        if len(ssid) > 32:
            errores.append("Máximo 32 caracteres")
        
        if ssid.strip() == '':
            errores.append("El nombre no puede ser solo espacios")
        
        # Verificar caracteres de control
        if any(ord(c) < 32 or ord(c) == 127 for c in ssid):
            errores.append("No se permiten caracteres especiales")
        
        return {
            "valido": len(errores) == 0,
            "errores": errores
        }
    
    def _simular_envio_sms(self, telefono: str, mensaje: str):
        """
        Simular envío de SMS
        En producción, usar Twilio, MessageBird, etc.
        """
        print(f"\n{'='*60}")
        print(f"📱 SMS SIMULADO")
        print(f"{'='*60}")
        print(f"Para: {telefono}")
        print(f"Mensaje: {mensaje}")
        print(f"{'='*60}\n")
    
    def _enviar_email(self, email_destino: str, asunto: str, mensaje: str):
        """
        Enviar token por correo electrónico
        En producción, usar SendGrid, Mailgun, AWS SES, etc.
        """
        try:
            # Configuración del servidor de correo (Gmail)
            smtp_server = "smtp.gmail.com"
            smtp_port = 587
            email_remitente = "bilirodriguestrebejo@gmail.com"  # Email configurado
            password = "tu-app-password-aqui"  # CAMBIAR POR TU APP PASSWORD
            
            # Crear mensaje
            msg = MIMEMultipart()
            msg['From'] = email_remitente
            msg['To'] = email_destino
            msg['Subject'] = asunto
            
            # Cuerpo del mensaje
            body = f"""
            Hola,
            
            {mensaje}
            
            Este código es válido por 10 minutos.
            
            Si no solicitaste este código, ignora este mensaje.
            
            Saludos,
            Equipo de Soporte ISP
            """
            msg.attach(MIMEText(body, 'plain'))
            
            # Enviar email
            server = smtplib.SMTP(smtp_server, smtp_port)
            server.starttls()
            server.login(email_remitente, password)
            text = msg.as_string()
            server.sendmail(email_remitente, email_destino, text)
            server.quit()
            
            print(f"\n{'='*60}")
            print(f"📧 EMAIL ENVIADO")
            print(f"{'='*60}")
            print(f"Para: {email_destino}")
            print(f"Asunto: {asunto}")
            print(f"{'='*60}\n")
            
            return True
            
        except Exception as e:
            print(f"\n❌ Error al enviar email: {str(e)}")
            print("💡 Tip: Configura tu email en auth_service.py línea ~490")
            return False
    
    def _simular_cambio_password_mikrotik(self, router_ip: str, 
                                          nueva_password: str) -> Dict:
        """
        Simular cambio de contraseña en MikroTik
        En producción, usar RouterOS API o SSH
        """
        print(f"\n{'='*60}")
        print(f"🔧 CAMBIO DE PASSWORD EN MIKROTIK (SIMULADO)")
        print(f"{'='*60}")
        print(f"Router IP: {router_ip}")
        print(f"Nueva password: {'*' * len(nueva_password)}")
        print(f"Comando: /interface wireless security-profiles set ...")
        print(f"{'='*60}\n")
        
        return {"exito": True}
    
    def _simular_cambio_ssid_mikrotik(self, router_ip: str, 
                                      nuevo_ssid: str) -> Dict:
        """
        Simular cambio de SSID en MikroTik
        En producción, usar RouterOS API o SSH
        """
        print(f"\n{'='*60}")
        print(f"🔧 CAMBIO DE SSID EN MIKROTIK (SIMULADO)")
        print(f"{'='*60}")
        print(f"Router IP: {router_ip}")
        print(f"Nuevo SSID: {nuevo_ssid}")
        print(f"Comando: /interface wireless set ssid={nuevo_ssid}")
        print(f"{'='*60}\n")
        
        return {"exito": True}
    
    def _simular_dispositivos_conectados(self) -> list:
        """
        Simular dispositivos conectados
        En producción, consultar tabla ARP de MikroTik
        """
        import random
        
        dispositivos_ejemplo = [
            {
                "mac": "AA:BB:CC:DD:EE:FF",
                "ip": "192.168.1.105",
                "nombre": "iPhone de Juan",
                "tipo": "celular",
                "conectado_desde": "2026-06-28T10:30:00",
                "activo": True
            },
            {
                "mac": "11:22:33:44:55:66",
                "ip": "192.168.1.108",
                "nombre": "Samsung Galaxy",
                "tipo": "celular",
                "conectado_desde": "2026-06-28T09:15:00",
                "activo": True
            },
            {
                "mac": "77:88:99:AA:BB:CC",
                "ip": "192.168.1.120",
                "nombre": "Laptop HP",
                "tipo": "computadora",
                "conectado_desde": "2026-06-28T08:00:00",
                "activo": True
            },
            {
                "mac": "DD:EE:FF:00:11:22",
                "ip": "192.168.1.125",
                "nombre": "PC Escritorio",
                "tipo": "computadora",
                "conectado_desde": "2026-06-27T18:30:00",
                "activo": True
            },
            {
                "mac": "33:44:55:66:77:88",
                "ip": "192.168.1.130",
                "nombre": "Smart TV Samsung",
                "tipo": "televisor",
                "conectado_desde": "2026-06-28T11:00:00",
                "activo": True
            }
        ]
        
        # Simular entre 3 y 6 dispositivos
        num_dispositivos = random.randint(3, 6)
        return dispositivos_ejemplo[:num_dispositivos]


# Importar json para usar en los métodos
import json

# Instancia global
auth_service = AuthService()