"""Entrar en Robots con la cuenta de PiarApp: código de autorización con PKCE, para un único cliente."""
import base64
import hashlib
import logging
import re
import secrets
from datetime import datetime, timedelta, timezone
from typing import List, Optional, Union
from urllib.parse import urlencode

from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.config import settings
from app.models.club import Club
from app.models.miembro_club import MiembroClub
from app.models.sso_codigo import SsoCodigo
from app.models.usuario import Usuario
from app.schemas.sso import (
    AutorizarRequest, CanjeRequest, ClubPublicoResponse, IdentidadInactivaResponse,
    IdentidadResponse, PertenenciaResponse
)
from app.utils.errores import ReglaIncumplida

logger = logging.getLogger(__name__)

CLIENTE_ID = "robots"
CLIENTE_NOMBRE = "Robots Cerdos Voladores"
VIDA_DEL_CODIGO = timedelta(seconds=60)
LARGO_MINIMO_DEL_SECRETO = 32
MAXIMO_DE_CLUBES = 500

# El nombre que pone routes/uploads.py. Según el frontal, el logo se guardó con dominio
# (a veces interno) o sin él, así que solo se aprovecha la ruta.
_LOGO_SUBIDO = re.compile(r"(?:https?://[^/]+)?(/uploads/images/[0-9a-f]{32}\.\w+)")


def _hash(codigo: str) -> str:
    return hashlib.sha256(codigo.encode()).hexdigest()


def _reto(verificador: str) -> str:
    """El code_challenge que corresponde a un verificador, con el método S256."""
    return base64.urlsafe_b64encode(hashlib.sha256(verificador.encode()).digest()).rstrip(b"=").decode()


def _logo_publico(logo_url: Optional[str]) -> Optional[str]:
    subido = _LOGO_SUBIDO.fullmatch(logo_url or "")
    if not subido or not settings.sso_robots_logo_base_url:
        return None
    return settings.sso_robots_logo_base_url.rstrip("/") + subido[1]


class SsoService:

    @staticmethod
    def exigir_configurado() -> None:
        secreto = settings.sso_robots_client_secret
        if secreto and len(secreto) < LARGO_MINIMO_DEL_SECRETO:
            logger.error("SSO_ROBOTS_CLIENT_SECRET es demasiado corto y no se usa")
        elif secreto and settings.sso_robots_redirect_uri:
            return
        raise ReglaIncumplida("El acceso a Robots no está configurado")

    @staticmethod
    def credenciales_validas(cliente: str, secreto: str) -> bool:
        # Las dos comparaciones se hacen siempre, y en tiempo constante
        cliente_ok = secrets.compare_digest(cliente.encode(), CLIENTE_ID.encode())
        secreto_ok = secrets.compare_digest(secreto.encode(), settings.sso_robots_client_secret.encode())
        return cliente_ok and secreto_ok

    @staticmethod
    def validar_cliente(client_id: str, redirect_uri: str) -> str:
        """Devuelve el nombre del cliente si la petición coincide entera con lo configurado."""
        SsoService.exigir_configurado()
        if client_id != CLIENTE_ID or redirect_uri != settings.sso_robots_redirect_uri:
            raise ReglaIncumplida("Este enlace no es válido. Vuelve a la web de la que venías e inténtalo de nuevo.")
        return CLIENTE_NOMBRE

    @staticmethod
    def autorizar(db: Session, usuario: Usuario, datos: AutorizarRequest) -> str:
        """Crea un código para el usuario y devuelve la dirección de vuelta completa."""
        SsoService.validar_cliente(datos.client_id, datos.redirect_uri)
        if datos.code_challenge_method != "S256":
            raise ReglaIncumplida("El método de comprobación no es válido")

        ahora = datetime.now(timezone.utc)
        db.execute(delete(SsoCodigo).where(SsoCodigo.caduca_en <= ahora))
        codigo = secrets.token_urlsafe(32)
        db.add(SsoCodigo(
            codigo_hash=_hash(codigo),
            usuario_id=usuario.id,
            redirect_uri=datos.redirect_uri,
            code_challenge=datos.code_challenge,
            caduca_en=ahora + VIDA_DEL_CODIGO,
        ))
        db.commit()
        separador = "&" if "?" in datos.redirect_uri else "?"
        return f"{datos.redirect_uri}{separador}{urlencode({'code': codigo, 'state': datos.state})}"

    @staticmethod
    def canjear(db: Session, datos: CanjeRequest) -> IdentidadResponse:
        # Leer y borrar es una sola orden: de dos canjes a la vez, solo uno recibe la fila.
        # El commit va antes de comprobar nada, para que un intento erróneo también lo gaste.
        fila = db.execute(
            delete(SsoCodigo)
            .where(SsoCodigo.codigo_hash == _hash(datos.code))
            .returning(SsoCodigo.usuario_id, SsoCodigo.redirect_uri, SsoCodigo.code_challenge,
                       (SsoCodigo.caduca_en > datetime.now(timezone.utc)).label("vigente"))
        ).first()
        db.commit()

        if (
            fila
            and fila.vigente
            and datos.grant_type == "authorization_code"
            and datos.redirect_uri == fila.redirect_uri
            and secrets.compare_digest(_reto(datos.code_verifier), fila.code_challenge)
        ):
            identidad = SsoService.identidad(db, fila.usuario_id)
            if identidad.activo:
                logger.info("El usuario %s ha entrado en Robots", fila.usuario_id)
                return identidad
        raise ReglaIncumplida("El código no es válido o ha caducado")

    @staticmethod
    def identidad(db: Session, usuario_id: int) -> Union[IdentidadResponse, IdentidadInactivaResponse]:
        usuario = db.get(Usuario, usuario_id)
        if not usuario or not usuario.activo:
            return IdentidadInactivaResponse(usuario_id=usuario_id)

        pertenencias = db.query(MiembroClub.club_id, MiembroClub.rol).filter(
            MiembroClub.usuario_id == usuario_id,
            MiembroClub.estado == "activo",
        ).order_by(MiembroClub.club_id, MiembroClub.id)
        # La base de datos admite pertenencias repetidas: vale la primera, como en rol_en_club
        roles = {}
        for club_id, rol in pertenencias:
            roles.setdefault(club_id, rol)
        return IdentidadResponse(
            usuario_id=usuario.id,
            nombre=usuario.nombre_completo,
            es_superadmin=bool(usuario.es_superadmin),
            clubes=[PertenenciaResponse(club_id=c, rol=r) for c, r in roles.items()],
        )

    @staticmethod
    def clubes(db: Session) -> List[ClubPublicoResponse]:
        """Todos, sin mirar Club.estado: se crean como inactivos y nada usa ese campo para dar acceso."""
        filas = db.query(Club.id, Club.nombre, Club.logo_url).order_by(Club.id).limit(MAXIMO_DE_CLUBES)
        return [
            ClubPublicoResponse(club_id=f.id, nombre=f.nombre, logo_url=_logo_publico(f.logo_url))
            for f in filas
        ]
