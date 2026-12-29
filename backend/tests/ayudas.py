"""Funciones compartidas por las pruebas."""
from datetime import datetime, timedelta

from app.database.db import SessionLocal
from app.models.club import Club
from app.models.invitacion import Invitacion
from app.models.miembro_club import MiembroClub
from app.models.usuario import Usuario
from app.services.auth_service import AuthService


def hacer_superadmin(email: str) -> None:
    """Solo un superadministrador puede crear clubes."""
    with SessionLocal() as db:
        db.query(Usuario).filter(Usuario.email == email).one().es_superadmin = True
        db.commit()


def crear_usuario(db, nombre: str, **extra) -> Usuario:
    usuario = Usuario(email=f"{nombre}@example.com", nombre_completo=nombre, activo=True, **extra)
    db.add(usuario)
    db.commit()
    return usuario


def crear_club(db, slug: str, creador: Usuario) -> Club:
    club = Club(nombre=slug, slug=slug, creador_id=creador.id)
    db.add(club)
    db.commit()
    return club


def unir(db, usuario: Usuario, club: Club, rol: str = "socio", estado: str = "activo") -> None:
    db.add(MiembroClub(usuario_id=usuario.id, club_id=club.id, rol=rol, estado=estado))
    db.commit()


def invitar(db, club: Club, email: str, creador: Usuario) -> Invitacion:
    invitacion = Invitacion(
        club_id=club.id, email=email, rol="socio", token=f"token-{email}", estado="pendiente",
        creado_por_id=creador.id, fecha_vencimiento=datetime.utcnow() + timedelta(days=7),
    )
    db.add(invitacion)
    db.commit()
    return invitacion


def cabeceras(usuario: Usuario) -> dict:
    return {"Authorization": f"Bearer {AuthService.crear_tokens(usuario).access_token}"}
