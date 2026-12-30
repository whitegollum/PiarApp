import ftplib
import threading
import time
from dataclasses import replace

import pytest

from config import Ajustes
from nueva_camara import guardar
from servidor import crear_servidor

IMAGEN = b"\xff\xd8\xff" + bytes(range(256)) * 1000 + b"\r\n\n\r\xff\xd9"


class Receptor:
    """El servidor de verdad, en un puerto libre, con las dos cámaras dadas de alta."""

    def __init__(self, raiz, **cambios):
        self.entrada = raiz / "entrada"
        self.usuarios = raiz / "camaras.json"
        self.claves = dict(guardar(self.usuarios, c) for c in ("1", "2"))
        self.ajustes = replace(
            Ajustes(self.entrada, self.usuarios, direccion="127.0.0.1", puerto=0, min_libre=0), **cambios)
        self.servidor = crear_servidor(self.ajustes)
        self.servidor.handler.auth_failed_timeout = 0
        self._seguir = True
        self._hilo = threading.Thread(target=self._atender, daemon=True)
        self._hilo.start()

    def _atender(self):
        while self._seguir:
            self.servidor.serve_forever(timeout=0.01, blocking=False)
        self.servidor.close_all()

    def parar(self):
        self._seguir = False
        self._hilo.join(5)
        assert not self._hilo.is_alive()

    def conectar(self, camara="1", clave=None):
        f = ftplib.FTP()
        f.connect("127.0.0.1", self.servidor.address[1], timeout=5)
        f.login(f"camara{camara}", self.claves[f"camara{camara}"] if clave is None else clave)
        return f

    def archivos(self, camara="1"):
        return sorted((self.entrada / camara).iterdir())

    def esperar(self, condicion):
        limite = time.monotonic() + 5
        while not condicion():
            assert time.monotonic() < limite, "No ha ocurrido a tiempo"
            time.sleep(0.01)


@pytest.fixture
def crear(tmp_path):
    creados = []

    def _crear(**cambios):
        creados.append(Receptor(tmp_path, **cambios))
        return creados[-1]

    yield _crear
    for r in creados:
        r.parar()


@pytest.fixture
def receptor(crear):
    return crear()
