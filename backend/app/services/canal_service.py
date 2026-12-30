"""Servicio de Canales - Coordinación de frecuencias entre pilotos"""
from contextlib import contextmanager
from sqlalchemy.orm import Session
from typing import Iterator, Literal, Optional, Union
import logging

from app.models.canal import CanalOcupacion
from app.models.club import Club
from app.models.invitado import InvitadoSesion
from app.models.usuario import Usuario
from app.schemas.canal import CanalEstado, CanalUsuario, CanalesPanel, Tecnologia
from app.utils.errores import Conflicto

logger = logging.getLogger(__name__)

TOTAL_CANALES = 8

# Subfrecuencias válidas por canal canónico: dos frecuencias físicas del mismo
# sistema (DJI O4 FCC) que caen dentro del mismo canal canónico pero no
# interfieren entre sí, por lo que pueden ocuparse/volar simultáneamente.
SUB_CANALES_VALIDOS = {
    5: {"O4-5", "O4-6"},
}


def _es_sub_canal_valido(canal_numero: int, sub_canal: Optional[str]) -> bool:
    if sub_canal is None:
        return True
    return sub_canal in SUB_CANALES_VALIDOS.get(canal_numero, set())


# Un socio o un invitado: los dos tienen canal_numero, sub_canal, tecnologia y en_vuelo
Piloto = Union[CanalOcupacion, InvitadoSesion]


def interferencia(a: Piloto, b: Piloto) -> Optional[Literal["segura", "posible"]]:
    """Si dos pilotos del mismo club se estorban. Los canales van numerados por frecuencia."""
    distancia = abs(a.canal_numero - b.canal_numero)
    if distancia == 0:
        frecuencias_distintas = a.sub_canal and b.sub_canal and a.sub_canal != b.sub_canal
        return None if frecuencias_distintas else "segura"
    if distancia > 1:
        return None
    if a.tecnologia is None or b.tecnologia is None:
        return "posible"
    return "segura" if a.tecnologia != b.tecnologia else None


def tecnologia_al_entrar(
    canal_numero: int, sub_canal: Optional[str], tecnologia: Optional[Tecnologia]
) -> Optional[Tecnologia]:
    """Comprueba la frecuencia pedida y devuelve la tecnología que se guarda."""
    if not _es_sub_canal_valido(canal_numero, sub_canal):
        raise Conflicto(f"Subfrecuencia '{sub_canal}' no válida para el Canal {canal_numero}")
    if sub_canal is None:
        return tecnologia
    if tecnologia == "analogico":
        raise Conflicto(f"{sub_canal} solo existe en DJI O4, que es digital")
    return "digital"


def poner_tecnologia(piloto: Piloto, tecnologia: Tecnologia) -> None:
    if piloto.tecnologia == tecnologia:
        return
    if piloto.en_vuelo:
        raise Conflicto("Aterriza antes de cambiar de gafas")
    piloto.tecnologia = tecnologia_al_entrar(piloto.canal_numero, piloto.sub_canal, tecnologia)


@contextmanager
def turno_del_club(db: Session, club_id: int) -> Iterator[None]:
    """Las operaciones de canales de un club, de una en una (CNL-23).

    Lo que se lee dentro ya incluye lo que guardó la anterior. El bloqueo se suelta siempre al
    salir, también si no se guarda nada: las rutas son `async def`, y una petición que lo esperase
    pararía el bucle de eventos, sin el que la que lo tiene no podría cerrar su sesión.
    SQLite no bloquea filas.
    """
    # key_share=True es FOR NO KEY UPDATE: no frena a quien crea algo que solo apunta al club
    db.query(Club.id).filter(Club.id == club_id).with_for_update(key_share=True).first()
    db.expire_all()
    try:
        yield
    finally:
        db.rollback()  # Tras un commit no deshace nada


class CanalService:
    """Servicio para gestión de canales de vuelo"""

    @staticmethod
    def obtener_panel(db: Session, club_id: int) -> CanalesPanel:
        """Obtener el estado completo del panel de canales (socios + invitados)"""
        ocupaciones = db.query(CanalOcupacion, Usuario.nombre_completo).join(
            Usuario, CanalOcupacion.usuario_id == Usuario.id
        ).filter(
            CanalOcupacion.club_id == club_id
        ).all()

        invitados = db.query(InvitadoSesion).filter(
            InvitadoSesion.club_id == club_id,
            InvitadoSesion.canal_numero.isnot(None),
        ).all()

        # Construir estado por canal
        canales = []
        for num in range(1, TOTAL_CANALES + 1):
            usuarios_canal = []
            en_vuelo = False
            piloto_volando = None

            for ocup, nombre_usuario in ocupaciones:
                if ocup.canal_numero == num:
                    usuarios_canal.append(CanalUsuario(
                        usuario_id=ocup.usuario_id,
                        nombre=nombre_usuario,
                        en_vuelo=ocup.en_vuelo,
                        es_invitado=False,
                        sub_canal=ocup.sub_canal,
                        tecnologia=ocup.tecnologia,
                    ))
                    if ocup.en_vuelo:
                        en_vuelo = True
                        piloto_volando = nombre_usuario

            for inv in invitados:
                if inv.canal_numero == num:
                    usuarios_canal.append(CanalUsuario(
                        usuario_id=0,
                        nombre=inv.nombre,
                        en_vuelo=inv.en_vuelo,
                        es_invitado=True,
                        sub_canal=inv.sub_canal,
                        tecnologia=inv.tecnologia,
                    ))
                    if inv.en_vuelo:
                        en_vuelo = True
                        piloto_volando = inv.nombre

            canales.append(CanalEstado(
                canal_numero=num,
                usuarios=usuarios_canal,
                en_vuelo=en_vuelo,
                piloto_volando=piloto_volando,
            ))

        return CanalesPanel(canales=canales)

    @staticmethod
    def _mi_ocupacion(db: Session, club_id: int, usuario_id: int) -> Optional[CanalOcupacion]:
        return db.query(CanalOcupacion).filter(
            CanalOcupacion.club_id == club_id,
            CanalOcupacion.usuario_id == usuario_id
        ).first()

    @staticmethod
    def ocupar_canal(
        db: Session,
        club_id: int,
        canal_numero: int,
        usuario_id: int,
        sub_canal: Optional[str] = None,
        tecnologia: Optional[Tecnologia] = None,
    ) -> None:
        """Un usuario ocupa un canal (opcionalmente una subfrecuencia del canal)"""
        tecnologia = tecnologia_al_entrar(canal_numero, sub_canal, tecnologia)
        with turno_del_club(db, club_id):
            actual = CanalService._mi_ocupacion(db, club_id, usuario_id)
            if actual is None:
                db.add(CanalOcupacion(
                    club_id=club_id,
                    canal_numero=canal_numero,
                    sub_canal=sub_canal,
                    tecnologia=tecnologia,
                    usuario_id=usuario_id,
                    en_vuelo=False
                ))
            elif (actual.canal_numero, actual.sub_canal) != (canal_numero, sub_canal):
                raise Conflicto(f"Ya estás en el Canal {actual.canal_numero}. Sal de él antes de entrar en otro.")
            elif tecnologia:
                poner_tecnologia(actual, tecnologia)
            db.commit()

    @staticmethod
    def cambiar_tecnologia(db: Session, club_id: int, usuario_id: int, tecnologia: Tecnologia) -> None:
        """El usuario cambia de gafas sin salir de su canal"""
        with turno_del_club(db, club_id):
            ocupacion = CanalService._mi_ocupacion(db, club_id, usuario_id)
            if ocupacion is None:
                raise Conflicto("No estás en ningún canal")
            poner_tecnologia(ocupacion, tecnologia)
            db.commit()

    @staticmethod
    def liberar_canal(db: Session, club_id: int, canal_numero: int, usuario_id: int) -> bool:
        """Un usuario libera un canal (deja de ocuparlo)"""
        ocupacion = db.query(CanalOcupacion).filter(
            CanalOcupacion.club_id == club_id,
            CanalOcupacion.canal_numero == canal_numero,
            CanalOcupacion.usuario_id == usuario_id
        ).first()

        if not ocupacion:
            return False

        db.delete(ocupacion)
        db.commit()
        return True

    @staticmethod
    def toggle_vuelo(db: Session, club_id: int, canal_numero: int, usuario_id: int) -> None:
        """Despega o aterriza en un canal"""
        with turno_del_club(db, club_id):
            ocupacion = CanalService._mi_ocupacion(db, club_id, usuario_id)
            if ocupacion is None or ocupacion.canal_numero != canal_numero:
                raise Conflicto("No estás en este canal")
            if not ocupacion.en_vuelo:
                CanalService.comprobar_despegue(db, ocupacion)
            ocupacion.en_vuelo = not ocupacion.en_vuelo
            db.commit()

    @staticmethod
    def comprobar_despegue(db: Session, piloto: Piloto) -> None:
        """Falla si vuela alguien que interfiere. Solo vale dentro de `turno_del_club`."""
        impide = CanalService.quien_impide_volar(db, piloto)
        if impide:
            nombre, canal = impide
            raise Conflicto(f"{nombre} está volando en el canal {canal} (R{canal}) e interfiere contigo")

    @staticmethod
    def quien_impide_volar(db: Session, piloto: Piloto) -> Optional[tuple[str, int]]:
        """Nombre y canal de quien vuela e interfiere con seguridad; el de canal más cercano primero.

        `piloto` está en tierra, así que no aparece entre los que vuelan.
        Una interferencia posible avisa en las pantallas, pero no impide despegar (CNL-28).
        """
        volando = db.query(CanalOcupacion, Usuario.nombre_completo).join(
            Usuario, CanalOcupacion.usuario_id == Usuario.id
        ).filter(
            CanalOcupacion.club_id == piloto.club_id, CanalOcupacion.en_vuelo.is_(True)
        ).order_by(CanalOcupacion.id).all()
        volando += db.query(InvitadoSesion, InvitadoSesion.nombre).filter(
            InvitadoSesion.club_id == piloto.club_id,
            InvitadoSesion.canal_numero.isnot(None),
            InvitadoSesion.en_vuelo.is_(True),
        ).order_by(InvitadoSesion.created_at, InvitadoSesion.token).all()

        impiden = [
            (nombre, otro.canal_numero) for otro, nombre in volando
            if interferencia(piloto, otro) == "segura"
        ]
        return min(impiden, key=lambda i: abs(i[1] - piloto.canal_numero), default=None)

    @staticmethod
    def reset_canales(db: Session, club_id: int) -> int:
        """Resetear todos los canales de un club (eliminar todas las ocupaciones)"""
        count = db.query(CanalOcupacion).filter(
            CanalOcupacion.club_id == club_id
        ).delete()
        db.commit()
        return count

    @staticmethod
    def reset_todos_los_clubes(db: Session) -> int:
        """Resetear canales de todos los clubes (para el job diario)"""
        count = db.query(CanalOcupacion).delete()
        db.commit()
        logger.info(f"Reset diario de canales: {count} ocupaciones eliminadas")
        return count
