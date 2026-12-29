"""Quién puede ver y cambiar la ficha y la foto de un socio."""
import pytest

from app.models.socio import Socio
from tests.test_permisos_y_migraciones import cabeceras, crear_club, crear_usuario, unir

PERSONALES = ("email", "telefono", "fecha_nacimiento", "direccion")


def test_listar_socios_exige_sesion(client):
    response = client.get("/api/socios/?club_id=1")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_un_token_mal_formado_no_vale(client):
    for cabecera in ("Bearer no-es-un-token", "Basic abc", "Bearer"):
        response = client.get("/api/socios/?club_id=1", headers={"Authorization": cabecera})
        assert response.status_code == 401, cabecera


@pytest.fixture
def gente(db):
    from datetime import datetime

    g = {n: crear_usuario(db, n) for n in ("titular", "admin", "companero", "ajeno", "inactivo", "exadmin")}
    g["superadmin"] = crear_usuario(db, "superadmin", es_superadmin=True)
    club, otro = crear_club(db, "a", g["admin"]), crear_club(db, "b", g["ajeno"])
    unir(db, g["titular"], club)
    unir(db, g["admin"], club, "administrador")
    unir(db, g["companero"], club)
    unir(db, g["inactivo"], club, estado="inactivo")
    unir(db, g["exadmin"], club, "administrador", "inactivo")
    unir(db, g["ajeno"], otro, "administrador")
    socio = Socio(
        club_id=club.id, usuario_id=g["titular"].id, nombre="Titular", email="t@example.com", telefono="600",
        direccion="Calle 1", fecha_nacimiento=datetime(1990, 1, 1), foto_carnet_blob=b"foto", foto_carnet_mime="image/png",
    )
    db.add(socio)
    db.commit()
    g["club_id"], g["ficha"] = club.id, f"/api/socios/{socio.id}"
    return g


@pytest.mark.parametrize("quien", ["titular", "admin", "superadmin"])
def test_ven_la_ficha_completa(client, gente, quien):
    h = cabeceras(gente[quien])
    [en_lista] = client.get(f"/api/socios/?club_id={gente['club_id']}", headers=h).json()
    for ficha in (en_lista, client.get(gente["ficha"], headers=h).json()):
        assert all(ficha[c] for c in PERSONALES)
    assert client.get(gente["ficha"] + "/foto", headers=h).content == b"foto"


def test_un_companero_ve_nombre_y_foto_pero_no_datos_personales(client, gente):
    h = cabeceras(gente["companero"])
    [en_lista] = client.get(f"/api/socios/?club_id={gente['club_id']}", headers=h).json()
    for ficha in (en_lista, client.get(gente["ficha"], headers=h).json()):
        assert ficha["nombre"] == "Titular" and ficha["tiene_foto"] is True
        assert [ficha[c] for c in PERSONALES] == [None] * 4
    assert client.get(gente["ficha"] + "/foto", headers=h).status_code == 200


@pytest.mark.parametrize("quien", ["ajeno", "inactivo", "exadmin"])
def test_quien_no_esta_activo_en_el_club_no_ve_nada(client, gente, quien):
    h = cabeceras(gente[quien])
    assert client.get(f"/api/socios/?club_id={gente['club_id']}", headers=h).status_code == 403
    assert client.get(gente["ficha"], headers=h).status_code == 404
    assert client.get(gente["ficha"] + "/foto", headers=h).status_code == 404


def test_la_foto_exige_sesion_y_no_se_guarda_en_cache_compartida(client, gente):
    assert client.get(gente["ficha"] + "/foto").status_code == 401
    respuesta = client.get(gente["ficha"] + "/foto", headers=cabeceras(gente["titular"]))
    assert respuesta.headers["cache-control"] == "private, no-store"


@pytest.mark.parametrize("quien, codigo", [
    ("titular", 200), ("admin", 200), ("companero", 403), ("ajeno", 403), ("exadmin", 403),
])
def test_quien_puede_editar(client, gente, quien, codigo):
    assert client.put(gente["ficha"], json={"telefono": "700"}, headers=cabeceras(gente[quien])).status_code == codigo


def test_un_administrador_desactivado_no_borra_fichas(client, gente):
    assert client.delete(gente["ficha"], headers=cabeceras(gente["exadmin"])).status_code == 403
