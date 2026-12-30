"""Receptor de imágenes de las cámaras por FTP. Solo permite subir.

Requisitos y diseño: docs/especificaciones/webcams-requisitos.md y webcams-diseno-tecnico.md
"""
import logging
import os
import posixpath
import secrets
import shutil
import signal
import sys
from datetime import datetime, timezone
from pathlib import Path

from pyftpdlib.handlers import DTPHandler, FTPHandler
from pyftpdlib.ioloop import IOLoop
from pyftpdlib.servers import FTPServer

from config import Ajustes, desde_entorno
from usuarios import CARPETAS, Autorizador

logger = logging.getLogger("ftp_camaras")

PARCIAL = ".parcial"
MAX_PENDIENTES = 10_000
MAX_RUTA = 500

# Lista cerrada: lo que no está aquí se rechaza, aunque la biblioteca lo admita
DE_LA_BIBLIOTECA = {"USER", "PASS", "QUIT", "NOOP", "SYST", "MODE", "STRU", "ALLO", "ABOR", "PASV", "EPSV"}
PROPIAS = {
    "STOR": "_subir", "TYPE": "_tipo", "FEAT": "_funciones", "OPTS": "_opciones",
    "CWD": "_entrar", "XCWD": "_entrar", "CDUP": "_salir", "XCUP": "_salir",
    "MKD": "_crear", "XMKD": "_crear", "PWD": "_donde", "XPWD": "_donde",
}


class Recepcion(DTPHandler):
    timeout = 60
    max_imagen: int

    def handle_read_event(self):
        super().handle_read_event()
        if self.tot_bytes_received > self.max_imagen and not self._closed:
            logger.warning("%s: imagen demasiado grande, se descarta", self.cmd_channel.username)
            self.transfer_finished = False
            self._resp = ("552 La imagen es demasiado grande.", logger.debug)
            self.close()


class Control(FTPHandler):
    banner = "Listo."
    timeout = 120
    max_login_attempts = 3
    use_sendfile = False
    ajustes: Ajustes

    def __init__(self, conn, server, ioloop=None):
        self._ruta = "/"
        self._parciales: set[str] = set()
        super().__init__(conn, server, ioloop)

    def pre_process_command(self, line, cmd, arg):
        if cmd[-4:] in ("ABOR", "QUIT"):  # Algunos clientes les anteponen bytes de control
            cmd = cmd[-4:]
        if cmd in DE_LA_BIBLIOTECA:
            super().pre_process_command(line, cmd, arg)
        elif not self.authenticated:
            self.respond("530 Primero hay que identificarse.")
        elif cmd in PROPIAS:
            getattr(self, PROPIAS[cmd])(arg)
        else:
            self.respond("550 No permitido.")

    def flush_account(self):
        super().flush_account()
        self._ruta = "/"

    # --- Carpetas: se contesta que sí sin tocar el disco, solo se anota dónde dice estar la cámara

    def _resolver(self, ruta: str) -> str:
        return "/" + posixpath.normpath(posixpath.join(self._ruta, ruta.replace("\\", "/"))).lstrip("/")

    def _entrar(self, ruta):
        nueva = self._resolver(ruta or "/")
        if len(nueva) > MAX_RUTA:
            self.respond("550 Ruta demasiado larga.")
            return
        self._ruta = nueva
        self.respond("250 Hecho.")

    def _salir(self, _):
        self._entrar("..")

    def _crear(self, _):
        self.respond('257 "/" Hecho.')

    def _donde(self, _):
        self.respond('257 "{}" Carpeta actual.'.format(self._ruta.replace('"', '""')))

    # --- Opciones

    def _tipo(self, _):
        # Siempre binario: en modo texto se perderían bytes de la imagen
        self._current_type = "i"
        self.respond("200 Hecho.")

    def _funciones(self, _):
        self.push("211-Funciones:\r\n EPSV\r\n PASV\r\n UTF8\r\n")
        self.respond("211 Fin.")

    def _opciones(self, arg):
        self.respond("200 Hecho." if arg.upper().startswith("UTF8") else "501 No disponible.")

    # --- Subida

    def _subir(self, ruta):
        destino = [p for p in self._resolver(ruta).split("/") if p]
        carpeta = self.authorizer.carpeta(self.username) if self.authorizer.has_user(self.username) else None
        if len(destino) < 2 or destino[0] != carpeta or ruta.endswith("/"):
            logger.warning("%s: subida fuera de su carpeta, rechazada", self.username)
            self.respond("550 Hay que subir a la carpeta de esta cámara.")
            return
        if self._parciales:
            self.respond("450 Hay otra subida en curso.")
            return
        casa = Path(self.fs.root)
        try:
            motivo = self._sin_sitio(casa)
        except OSError as error:
            logger.error("No se puede leer la carpeta de entrada: %s", error)
            motivo = "la carpeta no está disponible"
        if motivo:
            logger.error("%s: no se acepta la imagen, %s", self.username, motivo)
            self.respond("452 No hay sitio.")
            return
        # El nombre lo pone el servidor, con la hora de llegada. El de la cámara no se usa
        nombre = f"{datetime.now(timezone.utc):%Y%m%dT%H%M%S%f}Z-{secrets.token_hex(4)}{PARCIAL}"
        self._current_type = "i"
        guardada = super().ftp_STOR(str(casa / nombre))
        if guardada:
            self._parciales.add(guardada)

    def _sin_sitio(self, casa: Path) -> str | None:
        if shutil.disk_usage(casa).free < self.ajustes.min_libre:
            return "queda poco espacio libre en el servidor"
        total = cuantos = 0
        with os.scandir(casa) as archivos:
            for archivo in archivos:
                try:
                    total += archivo.stat().st_size
                    cuantos += 1
                except FileNotFoundError:  # PiarApp acaba de archivarla
                    continue
        if total >= self.ajustes.max_entrada or cuantos >= MAX_PENDIENTES:
            return "hay demasiadas imágenes sin archivar"
        return None

    def on_file_received(self, file):
        self._parciales.discard(file)
        try:
            os.replace(file, file.removesuffix(PARCIAL) + ".jpg")
        except OSError as error:
            logger.error("%s: no se ha podido guardar la imagen: %s", self.username, error)
            return
        logger.info("%s: imagen recibida", self.username)

    def on_incomplete_file_received(self, file):
        self._parciales.discard(file)
        self._borrar(file)

    def on_disconnect(self):
        # Subidas anunciadas que nunca llegaron a abrir la conexión de datos
        for file in self._parciales:
            self._borrar(file)
        self._parciales.clear()

    @staticmethod
    def _borrar(file):
        try:
            os.remove(file)
        except FileNotFoundError:
            pass
        except OSError as error:
            logger.error("No se ha podido borrar una subida incompleta: %s", error)


def preparar_entrada(dir_entrada: Path) -> None:
    for carpeta in CARPETAS:
        casa = dir_entrada / carpeta
        casa.mkdir(parents=True, exist_ok=True)
        for abandonada in casa.glob(f"*{PARCIAL}"):
            abandonada.unlink()


def crear_servidor(ajustes: Ajustes) -> FTPServer:
    preparar_entrada(ajustes.dir_entrada)
    recepcion = type("RecepcionConfigurada", (Recepcion,), {"max_imagen": ajustes.max_imagen})
    control = type("ControlConfigurado", (Control,), {
        "ajustes": ajustes,
        "authorizer": Autorizador(ajustes.usuarios, ajustes.dir_entrada),
        "dtp_handler": recepcion,
        "passive_ports": ajustes.puertos_pasivos,
        "masquerade_address": ajustes.ip_publica,
    })
    servidor = FTPServer((ajustes.direccion, ajustes.puerto), control, ioloop=IOLoop())
    servidor.max_cons = 64
    servidor.max_cons_per_ip = 8
    return servidor


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    # Anota cada conexión y cada orden; aquí solo interesan sus errores
    logging.getLogger("pyftpdlib").setLevel(logging.ERROR)
    servidor = crear_servidor(desde_entorno())
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    logger.info("Esperando imágenes en el puerto %s", servidor.address[1])
    try:
        servidor.serve_forever()
    finally:
        servidor.close_all()


if __name__ == "__main__":
    main()
