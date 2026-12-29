"""Servicio de invitaciones a clubes"""
from typing import Optional, List
from sqlalchemy import func
from sqlalchemy.orm import Session
from datetime import datetime, timedelta, timezone
import asyncio

from app.models.invitacion import Invitacion
from app.models.usuario import Usuario
from app.models.club import Club
from app.models.miembro_club import MiembroClub
from app.utils.security import AuthUtils
from app.services.email_service import EmailService, ErrorEmail
from app.config import settings


class InvitacionService:
    """Servicio para gestionar invitaciones a clubes"""
    
    DURACION_INVITACION_DIAS = settings.invitation_token_expiry_days
    
    @staticmethod
    def crear_invitacion(
        db: Session,
        club_id: int,
        email: str,
        rol: str = "socio",
        creado_por_id: Optional[int] = None,
        nombre_completo: Optional[str] = None
    ) -> Optional[Invitacion]:
        """Crea una invitación a un club o renueva la que esté pendiente. No envía el correo."""
        
        # Normalizar email
        email = email.lower().strip()
        
        # Verificar que el club existe
        club = db.query(Club).filter(Club.id == club_id).first()
        if not club:
            return None
        
        # Calcular fecha de vencimiento
        fecha_vencimiento = datetime.now(timezone.utc) + timedelta(
            days=InvitacionService.DURACION_INVITACION_DIAS
        )
        
        # Buscar si el usuario ya existe
        usuario_existente = db.query(Usuario).filter(
            Usuario.email == email
        ).first()
        
        # Si ya tiene una invitación en marcha se renueva: así el enlace que recibió sigue valiendo
        invitacion = db.query(Invitacion).filter(
            Invitacion.club_id == club_id,
            func.lower(Invitacion.email) == email,
            Invitacion.estado == "pendiente",
            Invitacion.fecha_vencimiento > datetime.now(timezone.utc)
        ).order_by(Invitacion.id.desc()).first()
        if not invitacion:
            invitacion = Invitacion(
                club_id=club_id,
                email=email,
                token=AuthUtils.generate_invitation_token(),
                estado="pendiente",
                creado_por_id=creado_por_id,
            )
            db.add(invitacion)

        invitacion.usuario_id = usuario_existente.id if usuario_existente else None
        invitacion.rol = rol
        invitacion.fecha_vencimiento = fecha_vencimiento
        invitacion.nombre_completo = nombre_completo or invitacion.nombre_completo
        db.commit()
        db.refresh(invitacion)
        return invitacion

    @staticmethod
    async def enviar_correos(invitaciones: List[Invitacion]) -> List[str]:
        """Envía los correos y devuelve las direcciones a las que no ha salido."""
        sin_correo: List[str] = []
        turno = asyncio.Semaphore(5)
        servidor_caido = False

        async def enviar(email: str, token: str, club: str, nombre: Optional[str], tiene_cuenta: bool):
            nonlocal servidor_caido
            async with turno:
                try:
                    if servidor_caido:
                        raise ErrorEmail("El servidor de correo ya ha fallado con otro mensaje.")
                    if tiene_cuenta:
                        await EmailService.enviar_invitacion_club(email, token, club)
                    else:
                        await EmailService.enviar_bienvenida_nuevo_usuario(email, nombre or email, club, token)
                except ErrorEmail as e:
                    servidor_caido = servidor_caido or not e.solo_este_correo
                    sin_correo.append(email)

        await asyncio.gather(*[
            enviar(i.email, i.token, i.club.nombre, i.nombre_completo, i.usuario_id is not None)
            for i in invitaciones
        ])
        return sin_correo

    @staticmethod
    def obtener_invitaciones_pendientes(
        db: Session,
        email: str
    ) -> List[Invitacion]:
        """Obtiene todas las invitaciones pendientes para un email"""
        
        # Normalizar email para la búsqueda
        email = email.lower().strip()
        
        invitaciones = db.query(Invitacion).filter(
            Invitacion.email == email,
            Invitacion.estado == "pendiente",
            Invitacion.fecha_vencimiento > datetime.now(timezone.utc)
        ).all()
        
        return invitaciones
    
    @staticmethod
    def aceptar_invitacion(
        db: Session,
        token: str,
        usuario_id: int
    ) -> bool:
        """Acepta una invitación y crea la membresía del club"""
        
        # Buscar la invitación
        invitacion = db.query(Invitacion).filter(
            Invitacion.token == token,
            Invitacion.estado == "pendiente",
            Invitacion.fecha_vencimiento > datetime.now(timezone.utc)
        ).first()
        
        if not invitacion:
            return False
        
        # Verificar que el usuario_id coincida con la invitación
        usuario = db.query(Usuario).filter(Usuario.id == usuario_id).first()
        # Validación agnóstica a mayúsculas por si existen remanentes legacy
        if not usuario or usuario.email.lower().strip() != invitacion.email.lower().strip():
            return False
        
        # Actualizar invitación
        invitacion.usuario_id = usuario_id
        invitacion.estado = "aceptada"
        invitacion.fecha_aceptacion = datetime.now(timezone.utc)
        
        # Crear membresía en el club
        miembro_existente = db.query(MiembroClub).filter(
            MiembroClub.usuario_id == usuario_id,
            MiembroClub.club_id == invitacion.club_id
        ).first()
        
        if not miembro_existente:
            miembro = MiembroClub(
                usuario_id=usuario_id,
                club_id=invitacion.club_id,
                rol=invitacion.rol,
                estado="activo",
                fecha_aprobacion=datetime.now(timezone.utc)
            )
            db.add(miembro)
        else:
            # Si ya la membresía existe, actualizar estado
            miembro_existente.estado = "activo"
            miembro_existente.rol = invitacion.rol
        
        db.commit()
        return True
    
    @staticmethod
    def anular_pendientes(db: Session, club_id: int, usuario: Usuario) -> None:
        """Al dar de baja a alguien, que no pueda volver a entrar solo con una invitación antigua."""
        db.query(Invitacion).filter(
            Invitacion.club_id == club_id,
            func.lower(Invitacion.email) == usuario.email.lower().strip(),
            Invitacion.estado == "pendiente"
        ).update({"estado": "expirada"}, synchronize_session=False)

    @staticmethod
    def rechazar_invitacion(db: Session, token: str) -> bool:
        """Rechaza una invitación"""
        
        invitacion = db.query(Invitacion).filter(
            Invitacion.token == token,
            Invitacion.estado == "pendiente"
        ).first()
        
        if not invitacion:
            return False
        
        invitacion.estado = "rechazada"
        db.commit()
        return True
    
    @staticmethod
    def obtener_invitaciones_del_club(
        db: Session,
        club_id: int,
        estado: Optional[str] = None
    ) -> List[Invitacion]:
        """Obtiene todas las invitaciones de un club (para admins)"""
        
        query = db.query(Invitacion).filter(
            Invitacion.club_id == club_id
        )
        
        if estado:
            query = query.filter(Invitacion.estado == estado)
        
        return query.all()
