"""Errores internos: el detalle va al registro y quien llama recibe un texto genérico."""
import logging

from fastapi import HTTPException, status

logger = logging.getLogger(__name__)


class ReglaIncumplida(Exception):
    """La lanzan los servicios, que no conocen HTTP. main.py la convierte en un 400 con su texto."""


class Conflicto(Exception):
    """Como la anterior, cuando lo impide el estado actual de los datos: un 409 con su texto."""


def error_interno(mensaje: str, status_code: int = status.HTTP_500_INTERNAL_SERVER_ERROR) -> HTTPException:
    """Para usar dentro de un except: `raise error_interno("Error al crear la copia") from e`."""
    logger.exception(mensaje)
    return HTTPException(
        status_code=status_code,
        detail=f"{mensaje}. El detalle está en el registro del servidor."
    )
