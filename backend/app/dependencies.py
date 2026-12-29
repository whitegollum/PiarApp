"""Quién puede hacer qué. Es el único sitio donde se comprueban sesión, pertenencia y rol."""
from typing import Optional

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database.db import get_db
from app.models.club import Club
from app.models.miembro_club import MiembroClub
from app.models.usuario import Usuario
from app.services.auth_service import AuthService

# auto_error=False: por defecto responde 403 sin sesión, y lo correcto es 401
security = HTTPBearer(auto_error=False)


# ==================== SESIÓN ====================

async def oauth2_scheme(credentials: Optional[HTTPAuthorizationCredentials] = Depends(security)):
    """Extrae el token del header Authorization"""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inicia sesión para continuar",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return credentials.credentials


async def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db)
) -> Usuario:
    """Obtiene el usuario actual desde el token JWT"""
    token_data = AuthService.validar_token(token)
    if not token_data:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Token inválido",
            headers={"WWW-Authenticate": "Bearer"},
        )

    usuario = AuthService.obtener_usuario_por_id(db, token_data.user_id)
    if not usuario:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario no encontrado")
    if not usuario.activo:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Usuario desactivado")
    return usuario


# ==================== ROL EN EL CLUB ====================

def rol_en_club(db: Session, usuario: Usuario, club_id: int) -> Optional[str]:
    """Rol en el club, o None si no pertenece o está desactivado. Un superadmin cuenta como administrador."""
    if usuario.es_superadmin:
        return "administrador"
    fila = db.query(MiembroClub.rol).filter(
        MiembroClub.club_id == club_id,
        MiembroClub.usuario_id == usuario.id,
        MiembroClub.estado == "activo",
    ).first()
    return fila.rol if fila else None


def exigir_admin(db: Session, usuario: Usuario, club_id: int) -> None:
    """Para las rutas que averiguan el club a partir de otro dato. Si va en la URL, usa requiere_admin."""
    if rol_en_club(db, usuario, club_id) != "administrador":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Solo los administradores del club pueden hacer esto"
        )


async def requiere_miembro(
    club_id: int,
    current_user: Usuario = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Usuario:
    """Usuario actual, si está activo en el club de la URL."""
    if not rol_en_club(db, current_user, club_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No tienes acceso a este club")
    # Solo un superadmin llega hasta aquí con un club que no existe
    if current_user.es_superadmin and not db.get(Club, club_id):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Club no encontrado")
    return current_user


async def requiere_admin(
    club_id: int,
    current_user: Usuario = Depends(requiere_miembro),
    db: Session = Depends(get_db)
) -> Usuario:
    """Usuario actual, si administra el club de la URL."""
    exigir_admin(db, current_user, club_id)
    return current_user


async def requiere_superadmin(current_user: Usuario = Depends(get_current_user)) -> Usuario:
    if not current_user.es_superadmin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Requiere privilegios de superadministrador"
        )
    return current_user
