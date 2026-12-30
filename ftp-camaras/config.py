"""Ajustes del receptor. Es el único archivo que lee el entorno."""
import ipaddress
import os
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Ajustes:
    dir_entrada: Path
    usuarios: Path
    ip_publica: str | None = None
    direccion: str = "0.0.0.0"
    puerto: int = 2121
    puertos_pasivos: range | None = None
    max_imagen: int = 5 * 1024 * 1024
    max_entrada: int = 500 * 1024 * 1024
    min_libre: int = 5 * 1024**3


def desde_entorno() -> Ajustes:
    ip = os.environ.get("FTP_IP_PUBLICA", "").strip()
    if ip:
        # En modo pasivo viaja dentro de la respuesta: un nombre no serviría
        ipaddress.IPv4Address(ip)
    primero, _, ultimo = os.environ.get("FTP_PUERTOS_PASIVOS", "50000-50019").partition("-")
    return Ajustes(
        dir_entrada=Path(os.environ.get("FTP_DIR_ENTRADA", "/entrada")),
        usuarios=Path(os.environ.get("FTP_USUARIOS", "/config/camaras.json")),
        ip_publica=ip or None,
        puerto=int(os.environ.get("FTP_PUERTO", "2121")),
        puertos_pasivos=range(int(primero), int(ultimo or primero) + 1),
        max_entrada=int(os.environ.get("FTP_MAX_ENTRADA_MB", "500")) * 1024**2,
        min_libre=int(float(os.environ.get("FTP_MIN_LIBRE_GB", "5")) * 1024**3),
    )
