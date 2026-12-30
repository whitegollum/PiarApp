"""Usuarios, contraseñas y bloqueos."""
import ftplib
import json
import logging
import os

import pytest

import usuarios
from nueva_camara import guardar


def rechazado(receptor, camara="1", clave="mala"):
    with pytest.raises(ftplib.error_perm, match="530"):
        receptor.conectar(camara, clave)


def test_anonimo_y_desconocido(receptor):
    """CAM-19."""
    f = ftplib.FTP()
    f.connect("127.0.0.1", receptor.servidor.address[1], timeout=5)
    with pytest.raises(ftplib.error_perm, match="530"):
        f.login()
    with pytest.raises(ftplib.error_perm, match="530"):
        f.login("camara3", "x")


def test_el_fallo_de_una_camara_no_bloquea_a_la_otra(receptor, monkeypatch):
    """CAM-19: las dos salen por la misma dirección."""
    ahora = [1000.0]
    monkeypatch.setattr(usuarios.time, "monotonic", lambda: ahora[0])
    for _ in range(usuarios.MAX_FALLOS):
        rechazado(receptor)
    rechazado(receptor, clave=receptor.claves["camara1"])
    receptor.conectar("2").quit()
    ahora[0] += usuarios.BLOQUEO_SEGUNDOS + 1
    receptor.conectar("1").quit()


def test_acertar_pone_los_fallos_a_cero(receptor):
    for _ in range(2):
        for _ in range(usuarios.MAX_FALLOS - 1):
            rechazado(receptor)
        receptor.conectar().quit()


def test_la_contrasena_no_se_guarda_ni_se_registra(receptor, caplog):
    """CAM-22."""
    caplog.set_level(logging.INFO)
    receptor.conectar().quit()
    rechazado(receptor, clave="secreto-mal-escrito")
    guardado = receptor.usuarios.read_text()
    assert "Contraseña errónea de camara1" in caplog.text
    for clave in (*receptor.claves.values(), "secreto-mal-escrito"):
        assert clave not in guardado and clave not in caplog.text


def test_cambiar_la_contrasena_sin_reiniciar(receptor):
    with pytest.raises(SystemExit, match="--cambiar"):
        guardar(receptor.usuarios, "1")
    vieja = receptor.claves["camara1"]
    _, nueva = guardar(receptor.usuarios, "1", cambiar=True)
    receptor.conectar("1", nueva).quit()
    rechazado(receptor, clave=vieja)
    receptor.conectar("2").quit()


@pytest.mark.parametrize("contenido", ["{", "[]", '{"camara1": {}}',
                                       json.dumps({"camara1": {"carpeta": "../x", "sal": "00", "clave": "00"}})])
def test_un_archivo_estropeado_no_deja_fuera_a_las_camaras(receptor, contenido):
    receptor.usuarios.write_text(contenido)
    receptor.conectar().quit()


def test_sin_archivo_de_usuarios_no_entra_nadie(receptor):
    os.remove(receptor.usuarios)
    rechazado(receptor, clave=receptor.claves["camara1"])


def test_limite_de_conexiones_por_direccion(receptor):
    abiertas = [receptor.conectar() for _ in range(receptor.servidor.max_cons_per_ip)]
    with pytest.raises(ftplib.error_temp, match="421"):
        receptor.conectar()
    abiertas[0].quit()
    receptor.esperar(lambda: len(receptor.servidor.ip_map) < receptor.servidor.max_cons_per_ip)
    receptor.conectar()
