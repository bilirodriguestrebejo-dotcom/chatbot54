"""
Sistema de base de datos para el chatbot ISP
Utiliza SQLite para simplicidad (fácil migración a PostgreSQL)
"""

import sqlite3
import json
from datetime import datetime
from pathlib import Path
from typing import Optional, List, Dict, Any


# ─────────────────────────────────────────────────────────────────────────────
# Cliente DEMO para presentaciones.
# Token FIJO y reutilizable: el mismo código sirve para iniciar sesión cuantas
# veces se quiera. El cliente demo se identifica por su número de teléfono.
# ─────────────────────────────────────────────────────────────────────────────
DEMO_CLIENTE_TELEFONO = "809-555-1234"
DEMO_CLIENTE_CODIGO = "CLIBILI"
DEMO_CLIENTE_NOMBRE = "Bili Rodriguez"
DEMO_TOKEN_FIJO = "BILI2024"


class Database:
    """Gestor de base de datos SQLite"""
    
    def __init__(self, db_path: str = None):
        if db_path is None:
            db_path = Path(__file__).resolve().parent.parent.parent / "chatbot_isp.db"
        
        self.db_path = str(db_path)
        self.init_database()
    
    def get_connection(self) -> sqlite3.Connection:
        """Obtener conexión a la base de datos"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row  # Permite acceso por nombre de columna
        conn.execute("PRAGMA foreign_keys = ON")
        return conn
    
    def init_database(self):
        """Crear tablas si no existen"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Tabla: clientes
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS clientes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                telefono VARCHAR(20) UNIQUE NOT NULL,
                nombre_completo VARCHAR(200) NOT NULL,
                email VARCHAR(200),
                codigo_cliente VARCHAR(50) UNIQUE,
                plan_internet VARCHAR(100),
                velocidad_contratada INTEGER,  -- Mbps
                fecha_alta TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                activo BOOLEAN DEFAULT TRUE,
                datos_router JSON,  -- {ip, usuario, password, modelo}
                direccion TEXT,
                ultimo_acceso TIMESTAMP,
                intentos_validacion INTEGER DEFAULT 0,
                bloqueado_hasta TIMESTAMP NULL
            )
        """)
        
        # Tabla: diagnosticos
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS diagnosticos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER NOT NULL,
                fecha_inicio TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                fecha_fin TIMESTAMP,
                medio_acceso VARCHAR(20),  -- 'wifi', 'cable'
                banda_wifi VARCHAR(20),  -- '2.4ghz', '5ghz'
                velocidad_descarga REAL,
                velocidad_subida REAL,
                resultado VARCHAR(50),  -- 'normal', 'lento', 'muy_lento'
                pasos_realizados JSON,
                escalado_a_asesor BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (cliente_id) REFERENCES clientes(id)
            )
        """)
        
        # Tabla: historial_cambios
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS historial_cambios (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER NOT NULL,
                tipo_cambio VARCHAR(50),  -- 'password_wifi', 'ssid', 'pool_ip'
                valor_anterior JSON,
                valor_nuevo JSON,
                fecha_cambio TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ip_router VARCHAR(45),
                usuario_sistema VARCHAR(100),  -- 'bot', 'asesor'
                confirmado BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (cliente_id) REFERENCES clientes(id)
            )
        """)
        
        # Tabla: casos_soporte
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS casos_soporte (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER NOT NULL,
                asesor_id INTEGER NULL,
                fecha_apertura TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                fecha_cierre TIMESTAMP,
                estado VARCHAR(20) DEFAULT 'abierto',  -- 'abierto', 'en_proceso', 'cerrado', 'cancelado'
                categoria VARCHAR(50),  -- 'lentitud', 'sin_internet', etc.
                prioridad VARCHAR(20) DEFAULT 'media',  -- 'baja', 'media', 'alta', 'critica'
                resumen TEXT,
                solucion TEXT,
                satisfaccion INTEGER CHECK(satisfaccion BETWEEN 1 AND 5),
                FOREIGN KEY (cliente_id) REFERENCES clientes(id)
            )
        """)
        
        # Tabla: visitas_tecnicas
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS visitas_tecnicas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER NOT NULL,
                caso_id INTEGER,
                fecha_programada TIMESTAMP NOT NULL,
                duracion_estimada INTEGER DEFAULT 60,  -- minutos
                tecnico_id INTEGER NULL,
                estado VARCHAR(20) DEFAULT 'programada',  -- 'programada', 'confirmada', 'en_proceso', 'completada', 'cancelada'
                direccion TEXT NOT NULL,
                notas_tecnico TEXT,
                calificacion INTEGER CHECK(calificacion BETWEEN 1 AND 5),
                fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                fecha_confirmacion TIMESTAMP,
                recordatorio_enviado BOOLEAN DEFAULT FALSE,
                FOREIGN KEY (cliente_id) REFERENCES clientes(id),
                FOREIGN KEY (caso_id) REFERENCES casos_soporte(id)
            )
        """)
        
        # Tabla: solicitudes_cambio_ip
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS solicitudes_cambio_ip (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER NOT NULL,
                fecha_solicitud TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                motivo VARCHAR(200),
                pool_anterior VARCHAR(50),
                pool_nuevo VARCHAR(50),
                aprobada BOOLEAN DEFAULT FALSE,
                aprobada_por VARCHAR(100),  -- 'bot', 'asesor', 'sistema'
                razon_rechazo TEXT,
                evidencia JSON,
                FOREIGN KEY (cliente_id) REFERENCES clientes(id)
            )
        """)
        
        # Tabla: blacklist_ips
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS blacklist_ips (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pool_ip VARCHAR(50) NOT NULL,
                ip_publica VARCHAR(45),
                motivo VARCHAR(200),
                fecha_reporte TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                resuelto BOOLEAN DEFAULT FALSE
            )
        """)
        
        # Tabla: logs_auditoria
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS logs_auditoria (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER,
                operacion VARCHAR(100) NOT NULL,
                detalles JSON,
                exito BOOLEAN NOT NULL,
                fecha TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                ip_origen VARCHAR(45),
                usuario_sistema VARCHAR(100),
                FOREIGN KEY (cliente_id) REFERENCES clientes(id)
            )
        """)
        
        # Tabla: tokens_validacion
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS tokens_validacion (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                cliente_id INTEGER NOT NULL,
                token VARCHAR(100) UNIQUE NOT NULL,
                tipo VARCHAR(20) DEFAULT 'sms',  -- 'sms', 'email', 'pin'
                fecha_creacion TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                fecha_expiracion TIMESTAMP NOT NULL,
                usado BOOLEAN DEFAULT FALSE,
                intentos INTEGER DEFAULT 0,
                FOREIGN KEY (cliente_id) REFERENCES clientes(id)
            )
        """)
        
        # Índices para mejorar rendimiento
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_clientes_telefono ON clientes(telefono)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_diagnosticos_cliente ON diagnosticos(cliente_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_casos_cliente ON casos_soporte(cliente_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_cambios_cliente ON historial_cambios(cliente_id)")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_tokens_cliente ON tokens_validacion(cliente_id)")
        
        conn.commit()
        conn.close()
        
        # Insertar datos de prueba si la tabla clientes está vacía
        self._insertar_datos_prueba()
    
    def _insertar_datos_prueba(self):
        """Insertar clientes de prueba para desarrollo"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        # Verificar si ya hay datos
        cursor.execute("SELECT COUNT(*) as total FROM clientes")
        resultado = cursor.fetchone()
        
        if resultado['total'] == 0:
            print("Insertando datos de prueba...")
            
            clientes_prueba = [
                ("809-555-0001", "Juan Pérez García", "juan.perez@email.com", "CLI001", "Plan Hogar 100Mbps", 100, 
                 '{"ip": "192.168.1.1", "usuario": "admin", "modelo": "MikroTik hAP ax"}',
                 "Calle Principal #123, Santo Domingo"),
                
                ("809-555-0002", "María López Fernández", "maria.lopez@email.com", "CLI002", "Plan Familiar 200Mbps", 200,
                 '{"ip": "192.168.2.1", "usuario": "admin", "modelo": "MikroTik RB750"}',
                 "Av. Independencia #456, Santiago"),
                
                ("809-555-0003", "Carlos Rodríguez", "carlos.rod@email.com", "CLI003", "Plan Básico 50Mbps", 50,
                 '{"ip": "192.168.3.1", "usuario": "admin", "modelo": "MikroTik hAP Lite"}',
                 "Calle Las Palmas #789, La Vega"),

                # Cliente DEMO (presentación) — usa el token fijo BILI2024
                (DEMO_CLIENTE_TELEFONO, DEMO_CLIENTE_NOMBRE, "bili.rodriguez@email.com",
                 DEMO_CLIENTE_CODIGO, "Plan Premium 300Mbps", 300,
                 '{"ip": "192.168.4.1", "usuario": "admin", "modelo": "MikroTik hAP ax"}',
                 "Av. Principal #100, Santo Domingo"),
            ]
            
            for cli in clientes_prueba:
                cursor.execute("""
                    INSERT INTO clientes 
                    (telefono, nombre_completo, email, codigo_cliente, plan_internet, 
                     velocidad_contratada, datos_router, direccion)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, cli)
            
            conn.commit()
            print(f"{len(clientes_prueba)} clientes de prueba insertados")

        # ── Garantizar que el cliente DEMO siempre exista (para presentaciones) ──
        # Se ejecuta SIEMPRE (aunque la tabla no esté vacía), de modo que el cliente
        # personalizado quede disponible incluso en bases de datos ya creadas.
        cursor.execute("SELECT id FROM clientes WHERE telefono = ?", (DEMO_CLIENTE_TELEFONO,))
        if not cursor.fetchone():
            cursor.execute("""
                INSERT INTO clientes
                (telefono, nombre_completo, email, codigo_cliente, plan_internet,
                 velocidad_contratada, datos_router, direccion)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                DEMO_CLIENTE_TELEFONO, DEMO_CLIENTE_NOMBRE, "bili.rodriguez@email.com",
                DEMO_CLIENTE_CODIGO, "Plan Premium 300Mbps", 300,
                '{"ip": "192.168.4.1", "usuario": "admin", "modelo": "MikroTik hAP ax"}',
                "Av. Principal #100, Santo Domingo",
            ))
            conn.commit()
            print(f"[DEMO] Cliente personalizado insertado: {DEMO_CLIENTE_NOMBRE} | "
                  f"Tel: {DEMO_CLIENTE_TELEFONO} | Codigo fijo: {DEMO_TOKEN_FIJO}")

        conn.close()
    
    # ==================== MÉTODOS DE CLIENTES ====================
    
    def buscar_cliente_por_telefono(self, telefono: str) -> Optional[Dict]:
        """Buscar cliente por número de teléfono"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM clientes 
            WHERE telefono = ? AND activo = TRUE
        """, (telefono,))
        
        resultado = cursor.fetchone()
        conn.close()
        
        if resultado:
            return dict(resultado)
        return None
    
    def buscar_cliente_por_codigo(self, codigo: str) -> Optional[Dict]:
        """Buscar cliente por código de cliente"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM clientes 
            WHERE codigo_cliente = ? AND activo = TRUE
        """, (codigo,))
        
        resultado = cursor.fetchone()
        conn.close()
        
        if resultado:
            return dict(resultado)
        return None
    
    def obtener_cliente(self, cliente_id: int) -> Optional[Dict]:
        """Obtener cliente por ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM clientes WHERE id = ?", (cliente_id,))
        resultado = cursor.fetchone()
        conn.close()
        
        if resultado:
            return dict(resultado)
        return None
    
    def actualizar_ultimo_acceso(self, cliente_id: int):
        """Actualizar fecha de último acceso"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE clientes 
            SET ultimo_acceso = CURRENT_TIMESTAMP 
            WHERE id = ?
        """, (cliente_id,))
        
        conn.commit()
        conn.close()
    
    def incrementar_intentos_validacion(self, cliente_id: int):
        """Incrementar contador de intentos de validación"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE clientes 
            SET intentos_validacion = intentos_validacion + 1 
            WHERE id = ?
        """, (cliente_id,))
        
        conn.commit()
        conn.close()
    
    def bloquear_cliente(self, cliente_id: int, minutos: int = 30):
        """Bloquear cliente por intentos fallidos"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE clientes 
            SET bloqueado_hasta = datetime('now', '+' || ? || ' minutes')
            WHERE id = ?
        """, (minutos, cliente_id))
        
        conn.commit()
        conn.close()
    
    def esta_bloqueado(self, cliente_id: int) -> bool:
        """Verificar si el cliente está bloqueado"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT bloqueado_hasta 
            FROM clientes 
            WHERE id = ? AND bloqueado_hasta > CURRENT_TIMESTAMP
        """, (cliente_id,))
        
        resultado = cursor.fetchone()
        conn.close()
        
        return resultado is not None
    
    # ==================== MÉTODOS DE TOKENS ====================
    
    def crear_token_validacion(self, cliente_id: int, tipo: str = 'sms',
                               expiracion_minutos: int = 10) -> str:
        """Crear token de validación temporal.
        
        Genera un codigo corto de 8 caracteres (alfanumerico en mayusculas) para
        que el usuario pueda introducirlo facilmente por SMS/chat. El mismo valor
        se almacena en la BD y se valida despues, evitando la discrepancia entre
        el codigo mostrado al usuario y el token almacenado.
        """
        import secrets
        import string

        conn = self.get_connection()
        cursor = conn.cursor()

        # ¿Es el cliente DEMO? → token FIJO y reutilizable para presentaciones.
        cursor.execute("SELECT telefono FROM clientes WHERE id = ?", (cliente_id,))
        cli_demo = cursor.fetchone()
        es_demo = cli_demo is not None and cli_demo['telefono'] == DEMO_CLIENTE_TELEFONO

        if es_demo:
            token = DEMO_TOKEN_FIJO
            expiracion_minutos = 525600  # 1 año: no expira durante la presentación
            # Limpiar tokens anteriores del demo para evitar acumulación / conflictos
            # de unicidad (la columna 'token' es UNIQUE).
            cursor.execute("DELETE FROM tokens_validacion WHERE cliente_id = ?", (cliente_id,))
        else:
            alfabeto = string.ascii_uppercase + string.digits
            token = "".join(secrets.choice(alfabeto) for _ in range(8))

        cursor.execute("""
            INSERT INTO tokens_validacion
            (cliente_id, token, tipo, fecha_expiracion)
            VALUES (?, ?, ?, datetime('now', '+' || ? || ' minutes'))
        """, (cliente_id, token, tipo, expiracion_minutos))

        conn.commit()
        conn.close()

        return token
    
    def validar_token(self, token: str) -> Optional[Dict]:
        """Validar token y retornar datos del cliente"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT t.*, c.* 
            FROM tokens_validacion t
            JOIN clientes c ON t.cliente_id = c.id
            WHERE t.token = ? 
            AND t.usado = FALSE 
            AND t.fecha_expiracion > CURRENT_TIMESTAMP
        """, (token,))
        
        resultado = cursor.fetchone()
        
        if resultado:
            # El token del cliente DEMO NUNCA se marca como usado → reutilizable
            # las veces que sean necesarias durante la presentación.
            es_demo = (resultado['telefono'] == DEMO_CLIENTE_TELEFONO
                       and token == DEMO_TOKEN_FIJO)
            if not es_demo:
                cursor.execute("""
                    UPDATE tokens_validacion
                    SET usado = TRUE
                    WHERE token = ?
                """, (token,))
                conn.commit()

            datos = dict(resultado)
            conn.close()
            return datos
        
        conn.close()
        return None
    
    def registrar_intento_fallido_token(self, token: str):
        """Registrar intento fallido de validación"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            UPDATE tokens_validacion 
            SET intentos = intentos + 1 
            WHERE token = ?
        """, (token,))
        
        conn.commit()
        conn.close()
    
    # ==================== MÉTODOS DE HISTORIAL ====================
    
    def registrar_cambio(self, cliente_id: int, tipo_cambio: str, 
                        valor_anterior: Dict = None, valor_nuevo: Dict = None,
                        ip_router: str = None, usuario_sistema: str = 'bot'):
        """Registrar cambio en historial"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO historial_cambios 
            (cliente_id, tipo_cambio, valor_anterior, valor_nuevo, ip_router, usuario_sistema)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (cliente_id, tipo_cambio, 
              json.dumps(valor_anterior) if valor_anterior else None,
              json.dumps(valor_nuevo) if valor_nuevo else None,
              ip_router, usuario_sistema))
        
        conn.commit()
        conn.close()
    
    def obtener_historial_cliente(self, cliente_id: int, limite: int = 20) -> List[Dict]:
        """Obtener historial de cambios de un cliente"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM historial_cambios 
            WHERE cliente_id = ?
            ORDER BY fecha_cambio DESC
            LIMIT ?
        """, (cliente_id, limite))
        
        resultados = [dict(row) for row in cursor.fetchall()]
        conn.close()
        
        return resultados
    
    # ==================== MÉTODOS DE DIAGNÓSTICOS ====================
    
    def crear_diagnostico(self, cliente_id: int) -> int:
        """Crear nuevo registro de diagnóstico"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO diagnosticos (cliente_id)
            VALUES (?)
        """, (cliente_id,))
        
        diagnostico_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return diagnostico_id
    
    def actualizar_diagnostico(self, diagnostico_id: int, **kwargs):
        """Actualizar diagnóstico"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        campos_permitidos = ['medio_acceso', 'banda_wifi', 'velocidad_descarga', 
                           'velocidad_subida', 'resultado', 'pasos_realizados', 
                           'escalado_a_asesor']
        
        updates = []
        valores = []
        
        for campo, valor in kwargs.items():
            if campo in campos_permitidos:
                if isinstance(valor, (dict, list)):
                    valor = json.dumps(valor)
                updates.append(f"{campo} = ?")
                valores.append(valor)
        
        if updates:
            valores.append(diagnostico_id)
            query = f"UPDATE diagnosticos SET {', '.join(updates)} WHERE id = ?"
            cursor.execute(query, valores)
            conn.commit()
        
        conn.close()
    
    def obtener_ultimo_diagnostico(self, cliente_id: int) -> Optional[Dict]:
        """Obtener último diagnóstico de un cliente"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            SELECT * FROM diagnosticos 
            WHERE cliente_id = ?
            ORDER BY fecha_inicio DESC
            LIMIT 1
        """, (cliente_id,))
        
        resultado = cursor.fetchone()
        conn.close()
        
        if resultado:
            return dict(resultado)
        return None
    
    # ==================== MÉTODOS DE CASOS ====================
    
    def crear_caso_soporte(self, cliente_id: int, categoria: str, 
                          prioridad: str = 'media', resumen: str = None) -> int:
        """Crear nuevo caso de soporte"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO casos_soporte 
            (cliente_id, categoria, prioridad, resumen)
            VALUES (?, ?, ?, ?)
        """, (cliente_id, categoria, prioridad, resumen))
        
        caso_id = cursor.lastrowid
        conn.commit()
        conn.close()
        
        return caso_id
    
    def obtener_caso(self, caso_id: int) -> Optional[Dict]:
        """Obtener caso por ID"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("SELECT * FROM casos_soporte WHERE id = ?", (caso_id,))
        resultado = cursor.fetchone()
        conn.close()
        
        if resultado:
            return dict(resultado)
        return None
    
    # ==================== MÉTODOS DE AUDITORÍA ====================
    
    def registrar_auditoria(self, cliente_id: int, operacion: str, 
                           detalles: Dict, exito: bool, 
                           ip_origen: str = None, usuario_sistema: str = 'bot'):
        """Registrar operación en logs de auditoría"""
        conn = self.get_connection()
        cursor = conn.cursor()
        
        cursor.execute("""
            INSERT INTO logs_auditoria 
            (cliente_id, operacion, detalles, exito, ip_origen, usuario_sistema)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (cliente_id, operacion, json.dumps(detalles), exito, ip_origen, usuario_sistema))
        
        conn.commit()
        conn.close()


# Instancia global de base de datos
db = Database()