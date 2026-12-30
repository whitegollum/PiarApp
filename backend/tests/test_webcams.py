"""Consulta de las webcams para los socios."""
from datetime import datetime, timedelta, timezone

import pytest

from app.config import settings
from app.services import camaras_config_service as cfg
from app.services import camaras_service as cs
from tests.ayudas import cabeceras, crear_club, crear_usuario, unir

UTC = timezone.utc
LLEGADA = datetime(2026, 12, 30, 16, 52, 7, 250000, tzinfo=UTC)


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "camaras_dir", str(tmp_path))
    return tmp_path


@pytest.fixture
def club(db):
    return crear_club(db, "ranchito", crear_usuario(db, "admin"))


@pytest.fixture
def socio(db, club):
    socio = crear_usuario(db, "socio")
    unir(db, socio, club)
    return socio


@pytest.fixture
def camara(db, raiz, club):
    camara = cfg.dar_de_alta(db, 1, "ranchito", "Pista")
    camara.ultima_imagen_en = LLEGADA
    # Lo que un socio no puede ver
    camara.url_recogida, camara.origen, camara.recogida_error = "cifrada", "http", "No responde"
    db.commit()
    archivar(LLEGADA)
    return camara


def archivar(instante):
    ruta = cs.ruta_archivo(1, instante)
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_bytes(b"x")


def pedir(client, club, usuario=None):
    return client.get(f"/api/clubes/{club.id}/camaras/ultimas", headers=cabeceras(usuario) if usuario else {})


def test_un_socio_ve_las_webcams_y_nada_de_la_recogida(client, db, club, camara, socio):
    """VIS-1, VIS-19: la comparación es exacta, para que no se cuele ningún campo."""
    cfg.dar_de_alta(db, 2, "ranchito", "Cielo")
    antes = datetime.now(UTC)
    r = pedir(client, club, socio)
    assert r.status_code == 200
    datos = r.json()
    ahora = datetime.fromisoformat(datos.pop("ahora").replace("Z", "+00:00"))
    assert antes <= ahora <= datetime.now(UTC)
    assert datos == {"zona_horaria": "Europe/Madrid", "camaras": [
        {"numero": 1, "nombre": "Pista", "ultima_imagen_en": "2026-12-30T16:52:07.250000Z"},
        {"numero": 2, "nombre": "Cielo", "ultima_imagen_en": None},
    ]}


def test_quien_puede_consultarlas(client, db, club, camara, socio):
    """VIS-18."""
    ajeno, suspendido = crear_usuario(db, "ajeno"), crear_usuario(db, "suspendido")
    unir(db, suspendido, club, estado="suspendido")
    otro = crear_club(db, "otro", ajeno)
    unir(db, ajeno, otro, "administrador")
    assert pedir(client, club).status_code == 401
    assert pedir(client, club, ajeno).status_code == 403
    assert pedir(client, club, suspendido).status_code == 403
    assert pedir(client, club, crear_usuario(db, "super", es_superadmin=True)).status_code == 200
    # En su club no salen las de otro
    r = pedir(client, otro, ajeno)
    assert (r.status_code, r.json()["camaras"]) == (200, [])


def test_un_socio_sigue_sin_ver_la_configuracion(client, club, camara, socio):
    """VIS-19."""
    assert client.get(f"/api/clubes/{club.id}/camaras", headers=cabeceras(socio)).status_code == 403


def test_sin_webcams_la_lista_va_vacia(client, db, raiz, club, camara, socio, monkeypatch):
    """VIS-2: desactivadas en la ficha, o en el servidor."""
    monkeypatch.setattr(settings, "camaras_dir", "")
    assert pedir(client, club, socio).json()["camaras"] == []
    monkeypatch.setattr(settings, "camaras_dir", str(raiz))
    assert len(pedir(client, club, socio).json()["camaras"]) == 1
    camara.origen = "desactivada"
    db.commit()
    assert pedir(client, club, socio).json()["camaras"] == []


def test_la_hora_es_la_de_la_foto_que_se_entrega(client, club, camara, socio):
    """VIS-10: si la limpieza borró la última, vale la que queda."""
    queda = LLEGADA.replace(second=0, microsecond=0) - timedelta(minutes=20)
    archivar(queda)
    cs.ruta_archivo(1, LLEGADA).unlink()
    [webcam] = pedir(client, club, socio).json()["camaras"]
    assert datetime.fromisoformat(webcam["ultima_imagen_en"].replace("Z", "+00:00")) == queda


@pytest.mark.parametrize("zona, sale", [
    ("Atlantic/Canary", "Atlantic/Canary"), (None, "Europe/Madrid"), ("", "Europe/Madrid"),
    ("Mal/Escrita", "Europe/Madrid"), ("../etc", "Europe/Madrid"), ("Europe", "Europe/Madrid"),
])
def test_la_zona_siempre_existe(client, db, club, camara, socio, zona, sale):
    """VIS-10: con una que no existe, el navegador falla al dar la hora."""
    club.zona_horaria = zona
    db.commit()
    assert pedir(client, club, socio).json()["zona_horaria"] == sale
