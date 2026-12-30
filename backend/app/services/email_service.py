"""Servicio de Email"""
import asyncio
import html
import logging
import smtplib
import socket
import ssl
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText

from app.config import settings
from app.database.db import SessionLocal
from app.models.system_config import SystemConfig

logger = logging.getLogger(__name__)

# Sin límite, un servidor que no contesta dejaría la petición esperando
TIEMPO_LIMITE_SMTP = 15


class ErrorEmail(Exception):
    """El correo no ha salido. El mensaje se puede enseñar a un administrador."""

    def __init__(self, mensaje: str, solo_este_correo: bool = False):
        super().__init__(mensaje)
        # False: el problema es del servidor, así que los demás correos tampoco saldrían
        self.solo_este_correo = solo_este_correo


def _explicar(error: Exception) -> ErrorEmail:
    if isinstance(error, smtplib.SMTPRecipientsRefused):
        return ErrorEmail("El servidor de correo no acepta esa dirección.", solo_este_correo=True)
    if isinstance(error, smtplib.SMTPAuthenticationError):
        return ErrorEmail("El servidor de correo rechaza el usuario o la contraseña. Gmail exige una contraseña de aplicación.")
    if isinstance(error, smtplib.SMTPSenderRefused):
        return ErrorEmail("El servidor de correo no acepta el remitente configurado.")
    if isinstance(error, ssl.SSLError):
        return ErrorEmail("Falla la conexión segura. Revisa las opciones TLS y SSL y el puerto.")
    if isinstance(error, TimeoutError):
        return ErrorEmail("El servidor de correo no responde. Revisa el servidor y el puerto.")
    if isinstance(error, socket.gaierror):
        return ErrorEmail("No se encuentra el servidor de correo. Revisa que el nombre esté bien escrito y guardado.")
    if isinstance(error, smtplib.SMTPServerDisconnected):
        return ErrorEmail("El servidor de correo ha cortado la conexión. Revisa la contraseña (Gmail exige una contraseña de aplicación), el puerto y las opciones TLS y SSL.")
    if isinstance(error, smtplib.SMTPConnectError) or (
        isinstance(error, OSError) and not isinstance(error, smtplib.SMTPException)
    ):
        return ErrorEmail("No se puede conectar con el servidor de correo. Revisa el servidor y el puerto.")
    return ErrorEmail("El servidor de correo ha devuelto un error.")


class EmailService:
    """Servicio para enviar emails. Todos los envíos lanzan ErrorEmail si el correo no sale."""

    @staticmethod
    def _get_frontend_url() -> str:
        with SessionLocal() as db:
            config = db.query(SystemConfig).first()
            url = config.frontend_url if config else None
        return (url or settings.frontend_url).rstrip("/")

    @staticmethod
    async def enviar_invitacion_club(email: str, token: str, club_nombre: str):
        """Enviar email de invitación a club"""
        base_url = EmailService._get_frontend_url()

        # URL para aceptar la invitación
        invitation_url = f"{base_url}/auth/aceptar-invitacion?token={token}"
        
        asunto = f"Invitación a {club_nombre} - PiarAPP"
        
        club_nombre = html.escape(club_nombre)

        # Cuerpo del email en HTML
        cuerpo_html = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <h2>¡Bienvenido a {club_nombre}!</h2>
                    <p>Has sido invitado a unirte a <strong>{club_nombre}</strong> en PiarAPP.</p>
                    
                    <p>Haz clic en el siguiente botón para aceptar la invitación:</p>
                    
                    <div style="margin: 30px 0; text-align: center;">
                        <a href="{invitation_url}" 
                           style="background-color: #007bff; color: white; padding: 12px 30px; 
                                  text-decoration: none; border-radius: 5px; display: inline-block;">
                            Aceptar Invitación
                        </a>
                    </div>
                    
                    <p>O copia este enlace en tu navegador:</p>
                    <p style="word-break: break-all; color: #666;">
                        {invitation_url}
                    </p>
                    
                    <p style="color: #999; font-size: 12px;">
                        Esta invitación expira en 30 días.
                    </p>
                    
                    <hr style="margin-top: 40px; border: none; border-top: 1px solid #ddd;">
                    <p style="color: #999; font-size: 12px; text-align: center;">
                        PiarAPP - Gestión de Clubs de Aeromodelismo<br>
                        {base_url}
                    </p>
                </div>
            </body>
        </html>
        """
        
        await EmailService._enviar_email(email, asunto, cuerpo_html)
    
    
    @staticmethod
    async def enviar_bienvenida_nuevo_usuario(email: str, nombre: str, club_nombre: str, token: str):
        """Enviar email de bienvenida a nuevo usuario con invitación"""
        base_url = EmailService._get_frontend_url()

        # URL para registrarse desde la invitación
        registro_url = f"{base_url}/auth/registrarse-desde-invitacion?token={token}"
        
        asunto = f"Bienvenido a PiarAPP - Invitación a {club_nombre}"
        
        nombre, club_nombre = html.escape(nombre), html.escape(club_nombre)

        cuerpo_html = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <h2>¡Bienvenido a PiarAPP, {nombre}!</h2>
                    <p>Has sido invitado a unirte a <strong>{club_nombre}</strong>.</p>
                    
                    <p>PiarAPP es una plataforma de gestión integral para clubs de aeromodelismo, 
                    con herramientas para:
                    </p>
                    <ul>
                        <li>Gestionar eventos y juntas</li>
                        <li>Compartir noticias y documentación</li>
                        <li>Administrar socios y votaciones</li>
                        <li>Publicar avisos y noticias del club</li>
                    </ul>
                    
                    <p>Haz clic en el siguiente botón para crear tu cuenta y aceptar la invitación:</p>
                    
                    <div style="margin: 30px 0; text-align: center;">
                        <a href="{registro_url}" 
                           style="background-color: #28a745; color: white; padding: 12px 30px; 
                                  text-decoration: none; border-radius: 5px; display: inline-block;">
                            Crear Cuenta y Unirme
                        </a>
                    </div>
                    
                    <p>O copia este enlace:</p>
                    <p style="word-break: break-all; color: #666;">
                        {registro_url}
                    </p>
                    
                     <p style="color: #999; font-size: 12px;">
                        Esta invitación expira en 30 días.
                    </p>
                    
                    <hr style="margin-top: 40px; border: none; border-top: 1px solid #ddd;">
                    <p style="color: #999; font-size: 12px; text-align: center;">
                        PiarAPP - Gestión de Clubs de Aeromodelismo<br>
                        {base_url}
                    </p>
                </div>
            </body>
        </html>
        """
        
        await EmailService._enviar_email(email, asunto, cuerpo_html)
    
    @staticmethod
    async def enviar_verificacion_email(email: str, token: str):
        """Enviar email de verificación"""
        base_url = EmailService._get_frontend_url()

        verification_url = f"{base_url}/auth/verificar-email?token={token}"
        
        asunto = "Verifica tu email en PiarAPP"
        
        cuerpo_html = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <h2>Verifica tu email</h2>
                    <p>Haz clic en el siguiente botón para verificar tu email:</p>
                    
                    <div style="margin: 30px 0; text-align: center;">
                        <a href="{verification_url}" 
                           style="background-color: #007bff; color: white; padding: 12px 30px; 
                                  text-decoration: none; border-radius: 5px; display: inline-block;">
                            Verificar Email
                        </a>
                    </div>
                    
                    <p>O copia este enlace:</p>
                    <p style="word-break: break-all; color: #666;">
                        {verification_url}
                    </p>
                    
                    <p style="color: #999; font-size: 12px;">
                        Este enlace expira en 24 horas.
                    </p>
                </div>
            </body>
        </html>
        """
        
        await EmailService._enviar_email(email, asunto, cuerpo_html)
    
    
    @staticmethod
    async def enviar_reset_contrasena(email: str, token: str):
        """Enviar email para resetear contraseña"""
        base_url = EmailService._get_frontend_url()

        reset_url = f"{base_url}/auth/reset-contrasena?token={token}"
        
        asunto = "Restablecer contraseña en PiarAPP"
        
        cuerpo_html = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <h2>Restablecer contraseña</h2>
                    <p>Recibimos una solicitud para restablecer tu contraseña en PiarAPP.</p>
                    
                    <p>Haz clic en el siguiente botón para crear una nueva contraseña:</p>
                    
                    <div style="margin: 30px 0; text-align: center;">
                        <a href="{reset_url}" 
                           style="background-color: #dc3545; color: white; padding: 12px 30px; 
                                  text-decoration: none; border-radius: 5px; display: inline-block;">
                            Restablecer Contraseña
                        </a>
                    </div>
                    
                    <p>O copia este enlace:</p>
                    <p style="word-break: break-all; color: #666;">
                        {reset_url}
                    </p>
                    
                    <p style="color: #999; font-size: 12px;">
                        Este enlace expira en 1 hora. Si no solicitaste este cambio, ignora este email.
                    </p>
                </div>
            </body>
        </html>
        """
        
        await EmailService._enviar_email(email, asunto, cuerpo_html)

    @staticmethod
    async def enviar_email_test(email: str, config: SystemConfig) -> dict:
        """Envía un correo de prueba y devuelve la configuración usada, sin la contraseña"""
        cuerpo_html = f"""
        <html>
            <body>
                <h2>¡Funciona!</h2>
                <p>Este es un email de prueba desde la configuración de PiarAPP.</p>
                <p><small>Email enviado el {time.strftime("%Y-%m-%d %H:%M:%S")}</small></p>
            </body>
        </html>
        """
        inicio = time.monotonic()
        await EmailService._enviar_email(email, "Email de prueba - PiarAPP", cuerpo_html)
        return {
            "steps": ["El servidor de correo ha aceptado el mensaje"],
            "config": {
                "smtp_server": config.smtp_server,
                "smtp_port": config.smtp_port,
                "smtp_username": config.smtp_username or "(sin usuario)",
                "smtp_from_email": config.smtp_from_email,
                "smtp_use_tls": config.smtp_use_tls,
                "smtp_use_ssl": config.smtp_use_ssl,
                "password_configured": bool(config.smtp_password),
            },
            "timing": {"total_seconds": round(time.monotonic() - inicio, 2)},
        }

    @staticmethod
    async def enviar_aviso_espacio_camaras(email: str, usado_gb: float, maximo_gb: float) -> None:
        """Avisa a un superadministrador de que las imágenes de las cámaras se acercan a su límite"""
        cuerpo_html = f"""
        <html>
            <body>
                <h2>Las cámaras están llenando su espacio</h2>
                <p>Sus imágenes ocupan {usado_gb:.1f} GB de los {maximo_gb:.1f} GB que tienen reservados en el servidor.</p>
                <p>Al llegar al máximo se borrarán las más antiguas.</p>
                <p>Si la limpieza diaria sigue en simulación, revísala y actívala.
                   Si ya está activa, baja la calidad de las fotos en las cámaras.</p>
            </body>
        </html>
        """
        await EmailService._enviar_email(email, "Las cámaras están llenando su espacio - PiarAPP", cuerpo_html)

    @staticmethod
    async def _enviar_email(destinatario: str, asunto: str, cuerpo_html: str) -> None:
        """Envía con el servidor configurado. Lanza ErrorEmail si no sale."""
        with SessionLocal() as db:
            config = db.query(SystemConfig).first()
            if not config or not config.smtp_server:
                logger.warning("Correo sin enviar: no hay servidor SMTP configurado")
                raise ErrorEmail("No hay servidor de correo configurado.")
            # Se copian los datos: el envío ocurre en otro hilo, ya sin la sesión
            smtp_config = {
                "server": config.smtp_server.strip(),
                "port": config.smtp_port,
                "user": config.smtp_username,
                "password": config.smtp_password,
                "from_email": config.smtp_from_email or "noreply@piarapp.com",
                "use_tls": config.smtp_use_tls,
                "use_ssl": config.smtp_use_ssl,
            }

        mensaje = MIMEMultipart("alternative")
        # En una sola línea: un salto permitiría añadir cabeceras
        mensaje["Subject"] = " ".join(asunto.split())
        mensaje["From"] = smtp_config["from_email"]
        mensaje["To"] = destinatario
        mensaje.attach(MIMEText(cuerpo_html, "html"))

        try:
            await asyncio.to_thread(EmailService._enviar_smtp, mensaje, smtp_config)
        except Exception as e:
            # El texto del error puede llevar la dirección: se anotan solo el tipo y el código
            logger.error(
                "Correo sin enviar: %s %s", type(e).__name__, getattr(e, "smtp_code", getattr(e, "errno", "")))
            raise _explicar(e) from e
        logger.info("Correo enviado")

    @staticmethod
    def _enviar_smtp(mensaje: MIMEMultipart, config: dict) -> None:
        """Enviar email usando SMTP (función síncrona)"""
        conectar = smtplib.SMTP_SSL if config["use_ssl"] else smtplib.SMTP
        with conectar(config["server"], config["port"], timeout=TIEMPO_LIMITE_SMTP) as server:
            if config["use_tls"] and not config["use_ssl"]:
                server.starttls()
            if config["user"] and config["password"]:
                server.login(config["user"], config["password"])
            server.send_message(mensaje)

    @staticmethod
    async def enviar_alerta_documentacion_usuario(
        email: str,
        nombre: str,
        club_nombre: str,
        tipo_documento: str,
        fecha_vencimiento: str,
        severidad: str,
        dias_diferencia: int
    ):
        """Enviar email de alerta de documentación vencida/por vencer"""
        base_url = EmailService._get_frontend_url()
        
        # URL para actualizar documentación
        docs_url = f"{base_url}/perfil/documentacion"
        
        # Colores según severidad
        colores = {
            "warning": "#FFC107",  # Amarillo
            "danger": "#DC3545",   # Rojo
            "critical": "#9C27B0"  # Morado
        }
        
        color = colores.get(severidad, "#FFC107")
        
        # El asunto usa el texto tal cual; el HTML, el escapado
        club_en_asunto = club_nombre
        nombre, club_nombre = html.escape(nombre), html.escape(club_nombre)
        tipo_documento, fecha_vencimiento = html.escape(tipo_documento), html.escape(fecha_vencimiento)

        # Mensajes según severidad
        if severidad == "warning":
            emoji = "\u26A0\uFE0F"  # ⚠️
            titulo_principal = "Recordatorio: Documento próximo a vencer"
            mensaje = f"Tu {tipo_documento} vence en {abs(dias_diferencia)} días (el {fecha_vencimiento})."
            accion = "Actualiza tu documentación antes de la fecha de vencimiento para evitar restricciones de acceso."
        elif severidad == "danger":
            emoji = "\u274C"  # ❌
            titulo_principal = "ATENCIÓN: Documento vencido"
            mensaje = f"Tu {tipo_documento} venció hace {abs(dias_diferencia)} días (el {fecha_vencimiento})."
            accion = "Es necesario que actualices tu documentación lo antes posible."
        else:  # critical
            emoji = "🚨"  # Sirena
            titulo_principal = "¡URGENTE! Documento vencido desde hace más de 2 meses"
            mensaje = f"Tu {tipo_documento} venció hace {abs(dias_diferencia)} días (el {fecha_vencimiento})."
            accion = "Tu acceso al club puede verse restringido hasta que actualices tu documentación. Por favor, actúa de inmediato."
        
        asunto = f"{emoji} {club_en_asunto} - {titulo_principal}"
        
        cuerpo_html = f"""
        <html>
            <body style="font-family: Arial, sans-serif; color: #333; line-height: 1.6;">
                <div style="max-width: 600px; margin: 0 auto; padding: 20px;">
                    <div style="background-color: {color}; color: white; padding: 20px; border-radius: 5px 5px 0 0; text-align: center;">
                        <h1 style="margin: 0; font-size: 24px;">{emoji} {titulo_principal}</h1>
                    </div>
                    
                    <div style="background-color: #f8f9fa; padding: 30px; border-radius: 0 0 5px 5px;">
                        <p>Hola <strong>{nombre}</strong>,</p>
                        
                        <p style="font-size: 16px; background-color: white; padding: 15px; border-left: 4px solid {color}; margin: 20px 0;">
                            {mensaje}
                        </p>
                        
                        <p>{accion}</p>
                        
                        <div style="margin: 30px 0; text-align: center;">
                            <a href="{docs_url}" 
                               style="background-color: {color}; color: white; padding: 14px 35px; 
                                      text-decoration: none; border-radius: 5px; display: inline-block; font-weight: bold;">
                                Actualizar Mi Documentación
                            </a>
                        </div>
                        
                        <p style="color: #666; font-size: 14px;">
                            <strong>Club:</strong> {club_nombre}<br>
                            <strong>Documento:</strong> {tipo_documento}<br>
                            <strong>Fecha de vencimiento:</strong> {fecha_vencimiento}
                        </p>
                        
                        <p style="color: #999; font-size: 12px; margin-top: 30px;">
                            Si ya has actualizado tu documentación, por favor ignora este mensaje. 
                            Los cambios pueden tardar hasta 24 horas en reflejarse.
                        </p>
                    </div>
                    
                    <hr style="margin-top: 40px; border: none; border-top: 1px solid #ddd;">
                    <p style="color: #999; font-size: 12px; text-align: center;">
                        PiarAPP - {club_nombre}<br>
                        {base_url}
                    </p>
                </div>
            </body>
        </html>
        """
        
        await EmailService._enviar_email(email, asunto, cuerpo_html)
