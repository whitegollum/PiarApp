"""Subir imágenes: carpetas, nombres, límites y cortes."""
import ftplib
import io
import os
import re
import socket
import struct
from datetime import datetime, timedelta, timezone

import pytest

import servidor
from conftest import IMAGEN


def subir(f, ruta="1/foto.jpg", datos=IMAGEN):
    return f.storbinary(f"STOR {ruta}", io.BytesIO(datos))


@pytest.mark.parametrize("entrar, ruta", [
    ([], "/1/foto.jpg"),
    ([], "1/foto.jpg"),
    ([], "1\\foto.jpg"),
    (["1"], "foto.jpg"),
    (["/1", "2026", "12"], "foto.jpg"),
    (["1", "2026", ".."], "foto.jpg"),
])
def test_la_carpeta_indica_la_camara(receptor, entrar, ruta):
    """CAM-2, CAM-3: vale cualquier forma de llegar a la carpeta, también con subcarpetas."""
    f = receptor.conectar()
    for carpeta in entrar:
        f.mkd(carpeta)
        f.cwd(carpeta)
    subir(f, ruta)
    receptor.esperar(lambda: [a.suffix for a in receptor.archivos()] == [".jpg"])
    assert receptor.archivos()[0].read_bytes() == IMAGEN
    assert receptor.archivos("2") == []


@pytest.mark.parametrize("entrar, ruta", [
    ("/", "foto.jpg"), ("/", "3/foto.jpg"), ("/", "2/foto.jpg"), ("2", "foto.jpg"),
    ("1", "../2/foto.jpg"), ("1", "../../../foto.jpg"), ("/", "1"), ("/", "1/"), ("/", "10/foto.jpg"),
])
def test_fuera_de_su_carpeta_se_rechaza(receptor, entrar, ruta):
    """CAM-2, CAM-17."""
    f = receptor.conectar()
    f.cwd(entrar)
    with pytest.raises(ftplib.error_perm, match="550"):
        subir(f, ruta)
    assert receptor.archivos("1") == receptor.archivos("2") == []


def test_cada_camara_a_la_suya_a_la_vez(receptor):
    """CAM-1: dos subidas simultáneas."""
    f1, f2 = receptor.conectar("1"), receptor.conectar("2")
    d1, d2 = f1.transfercmd("STOR 1/a.jpg"), f2.transfercmd("STOR 2/a.jpg")
    d1.sendall(b"uno")
    d2.sendall(b"dos")
    d1.close(), d2.close()
    f1.voidresp(), f2.voidresp()
    receptor.esperar(lambda: [a.suffix for c in "12" for a in receptor.archivos(c)] == [".jpg"] * 2)
    assert [receptor.archivos(c)[0].read_bytes() for c in "12"] == [b"uno", b"dos"]


def test_el_mismo_nombre_no_pisa_la_anterior(receptor):
    """CAM-3, CAM-17."""
    f = receptor.conectar()
    subir(f, datos=b"primera")
    subir(f, datos=b"segunda")
    receptor.esperar(lambda: [a.suffix for a in receptor.archivos()] == [".jpg", ".jpg"])
    assert [a.read_bytes() for a in receptor.archivos()] == [b"primera", b"segunda"]


def test_el_nombre_es_la_hora_de_llegada_en_utc(receptor):
    """CAM-7: no se usa el nombre ni el reloj de la cámara."""
    subir(receptor.conectar(), "1/19990101000000.jpg")
    receptor.esperar(lambda: [a.suffix for a in receptor.archivos()] == [".jpg"])
    hora = re.fullmatch(r"(\d{8}T\d{12})Z-[0-9a-f]{8}\.jpg", receptor.archivos()[0].name)[1]
    llegada = datetime.strptime(hora, "%Y%m%dT%H%M%S%f").replace(tzinfo=timezone.utc)
    assert abs(datetime.now(timezone.utc) - llegada) < timedelta(seconds=30)


def test_en_modo_texto_no_se_estropea(receptor):
    f = receptor.conectar()
    f.sendcmd("TYPE A")
    d = f.transfercmd("STOR 1/a.jpg")
    d.sendall(IMAGEN)
    d.close()
    f.voidresp()
    receptor.esperar(lambda: [a.suffix for a in receptor.archivos()] == [".jpg"])
    assert receptor.archivos()[0].read_bytes() == IMAGEN


def test_demasiado_grande_se_corta_y_se_borra(crear):
    """CAM-18."""
    receptor = crear(max_imagen=100_000)
    with pytest.raises((ftplib.Error, OSError)):
        subir(receptor.conectar(), datos=b"x" * 3_000_000)
    receptor.esperar(lambda: receptor.archivos() == [])
    subir(receptor.conectar(), datos=b"x" * 100_000)
    receptor.esperar(lambda: [a.suffix for a in receptor.archivos()] == [".jpg"])


def test_mientras_sube_no_tiene_nombre_definitivo(receptor):
    """CAM-4: PiarApp solo mira los .jpg."""
    f = receptor.conectar()
    d = f.transfercmd("STOR 1/a.jpg")
    d.sendall(b"mitad")
    receptor.esperar(lambda: len(receptor.archivos()) == 1)
    assert receptor.archivos()[0].suffix == ".parcial"
    d.close()
    receptor.esperar(lambda: [a.suffix for a in receptor.archivos()] == [".jpg"])


def test_si_se_corta_la_sesion_se_borra_lo_subido(receptor):
    """CAM-4."""
    f = receptor.conectar()
    d = f.transfercmd("STOR 1/a.jpg")
    d.sendall(b"mitad")
    receptor.esperar(lambda: len(receptor.archivos()) == 1)
    # Cierre brusco de la conexión de control, con la de datos aún abierta
    f.sock.setsockopt(socket.SOL_SOCKET, socket.SO_LINGER, struct.pack("hh" if os.name == "nt" else "ii", 1, 0))
    f.close()
    receptor.esperar(lambda: receptor.archivos() == [])
    d.close()


def test_una_subida_anunciada_que_no_llega_no_deja_restos(receptor):
    f = receptor.conectar()
    f.sendcmd("STOR 1/a.jpg")
    assert len(receptor.archivos()) == 1
    with pytest.raises(ftplib.error_temp, match="450"):
        f.sendcmd("STOR 1/b.jpg")
    f.close()
    receptor.esperar(lambda: receptor.archivos() == [])


def test_al_arrancar_borra_solo_las_subidas_a_medias(crear, tmp_path):
    casa = tmp_path / "entrada" / "1"
    casa.mkdir(parents=True)
    (casa / "vieja.parcial").write_bytes(b"x")
    (casa / "buena.jpg").write_bytes(b"x")
    assert [a.name for a in crear().archivos()] == ["buena.jpg"]


@pytest.mark.parametrize("cambios", [{"max_entrada": 10}, {"min_libre": 2**60}])
def test_sin_sitio_se_rechaza(crear, tmp_path, cambios):
    """CAM-14: se protege el disco del servidor."""
    receptor = crear(**cambios)
    (receptor.entrada / "1" / "pendiente.jpg").write_bytes(b"x" * 10)
    with pytest.raises(ftplib.error_temp, match="452"):
        subir(receptor.conectar())
    assert len(receptor.archivos()) == 1


def test_demasiados_archivos_pendientes(receptor, monkeypatch):
    """Muchos archivos diminutos también llenan un disco."""
    monkeypatch.setattr(servidor, "MAX_PENDIENTES", 2)
    f = receptor.conectar()
    subir(f, datos=b"x"), subir(f, datos=b"x")
    with pytest.raises(ftplib.error_temp, match="452"):
        subir(f, datos=b"x")


def test_la_entrada_llena_de_una_camara_no_afecta_a_la_otra(crear):
    receptor = crear(max_entrada=10)
    (receptor.entrada / "1" / "pendiente.jpg").write_bytes(b"x" * 10)
    subir(receptor.conectar("2"), "2/a.jpg")
    receptor.esperar(lambda: [a.suffix for a in receptor.archivos("2")] == [".jpg"])
