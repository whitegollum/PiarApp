"""Entrar en Robots con la cuenta de PiarApp. Contrato: docs/especificaciones/peticion-piarapp.md"""
import base64
import hashlib
import logging
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from threading import Barrier
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.models.sso_codigo import SsoCodigo
from app.services import data_transfer
from tests.ayudas import cabeceras, crear_club, crear_usuario, unir

VUELTA = "https://robots.cerdosvoladores.org/api/auth/vuelta"
SECRETO = "secreto-de-pruebas-con-mas-de-32-caracteres"
VERIFICADOR = "verificador-de-pruebas-con-mas-de-43-caracteres-de-largo"
RETO = base64.urlsafe_b64encode(hashlib.sha256(VERIFICADOR.encode()).digest()).rstrip(b"=").decode()
ROBOTS = ("robots", SECRETO)
SIN_CONFIGURAR = {"detail": "El acceso a Robots no está configurado"}


@pytest.fixture(autouse=True)
def configurado(monkeypatch):
    monkeypatch.setattr(settings, "sso_robots_client_secret", SECRETO)
    monkeypatch.setattr(settings, "sso_robots_redirect_uri", VUELTA)
    monkeypatch.setattr(settings, "sso_robots_logo_base_url", "https://app2.cerdosvoladores.org")


@pytest.fixture
def ana(db):
    return crear_usuario(db, "Ana")


def peticion(**cambios):
    return {"client_id": "robots", "redirect_uri": VUELTA, "state": "abc", "code_challenge": RETO,
            "code_challenge_method": "S256", **cambios}


def pedir_codigo(client, usuario) -> str:
    r = client.post("/api/sso/autorizar", json=peticion(), headers=cabeceras(usuario))
    assert r.status_code == 200, r.text
    return parse_qs(urlsplit(r.json()["destino"]).query)["code"][0]


def canjear(client, codigo, auth=ROBOTS, **cambios):
    return client.post("/api/sso/token", auth=auth, json={
        "grant_type": "authorization_code", "code": codigo, "redirect_uri": VUELTA,
        "code_verifier": VERIFICADOR, **cambios})


# ==================== PANTALLA ====================

def test_la_pantalla_comprueba_el_cliente_sin_sesion(client):
    r = client.get("/api/sso/cliente", params={"client_id": "robots", "redirect_uri": VUELTA})
    assert (r.status_code, r.json()) == (200, {"nombre": "Robots Cerdos Voladores"})


@pytest.mark.parametrize("cambios", [
    {"client_id": "otro"},
    {"redirect_uri": "https://malo.example.com/api/auth/vuelta"},
    {"redirect_uri": VUELTA + "/"},
    {"redirect_uri": VUELTA + "?x=1"},
    {"redirect_uri": VUELTA.replace("https", "http")},
    {"redirect_uri": VUELTA.upper()},
    {"redirect_uri": ""},
])
def test_otro_cliente_u_otra_vuelta_no_redirigen(client, db, ana, cambios):
    datos = peticion(**cambios)
    r = client.get("/api/sso/cliente", params={k: datos[k] for k in ("client_id", "redirect_uri")})
    assert r.status_code == 400
    r = client.post("/api/sso/autorizar", json=datos, headers=cabeceras(ana))
    assert r.status_code == 400
    assert "destino" not in r.json()
    assert db.query(SsoCodigo).count() == 0


def test_solo_se_admite_s256(client, ana):
    for metodo in ("plain", "s256", ""):
        r = client.post("/api/sso/autorizar", json=peticion(code_challenge_method=metodo), headers=cabeceras(ana))
        assert r.status_code == 400


def test_autorizar_exige_sesion(client):
    assert client.post("/api/sso/autorizar", json=peticion()).status_code == 401


def test_el_destino_devuelve_el_state_sin_tocar(client, ana):
    state = "a b&c=d#ñ/+%20"
    r = client.post("/api/sso/autorizar", json=peticion(state=state), headers=cabeceras(ana))
    destino = r.json()["destino"]
    assert destino.startswith(VUELTA + "?")
    assert parse_qs(urlsplit(destino).query)["state"] == [state]


def test_el_codigo_se_guarda_como_hash_y_dura_un_minuto(client, db, ana):
    codigo = pedir_codigo(client, ana)
    fila = db.query(SsoCodigo).one()
    assert fila.codigo_hash == hashlib.sha256(codigo.encode()).hexdigest()
    assert (fila.usuario_id, fila.redirect_uri, fila.code_challenge) == (ana.id, VUELTA, RETO)
    caduca = fila.caduca_en.replace(tzinfo=fila.caduca_en.tzinfo or timezone.utc)
    assert timedelta(seconds=50) < caduca - datetime.now(timezone.utc) <= timedelta(seconds=60)


# ==================== IDENTIDAD ====================

def test_la_identidad_solo_lleva_los_campos_del_contrato(client, db, ana):
    ana.nombre_completo = "Ana García"
    ana.google_id = "g-1"
    club, otro = crear_club(db, "uno", ana), crear_club(db, "dos", ana)
    unir(db, ana, club, "administrador")
    unir(db, ana, otro, "socio")
    esperada = {
        "usuario_id": ana.id, "activo": True, "nombre": "Ana García", "es_superadmin": False,
        "clubes": [{"club_id": club.id, "rol": "administrador"}, {"club_id": otro.id, "rol": "socio"}],
    }
    r = canjear(client, pedir_codigo(client, ana))
    assert (r.status_code, r.json()) == (200, esperada)
    assert r.headers["cache-control"] == "no-store"
    r = client.get(f"/api/sso/usuarios/{ana.id}", auth=ROBOTS)
    assert (r.status_code, r.json()) == (200, esperada)


def test_solo_cuentan_las_pertenencias_activas(client, db, ana):
    activo = crear_club(db, "activo", ana)
    unir(db, ana, activo)
    for estado in ("inactivo", "pendiente", "suspendido"):
        unir(db, ana, crear_club(db, estado, ana), "administrador", estado=estado)
    assert canjear(client, pedir_codigo(client, ana)).json()["clubes"] == [{"club_id": activo.id, "rol": "socio"}]


def test_una_pertenencia_repetida_sale_una_vez(client, db, ana):
    club = crear_club(db, "uno", ana)
    unir(db, ana, club, "socio")
    unir(db, ana, club, "administrador")
    r = client.get(f"/api/sso/usuarios/{ana.id}", auth=ROBOTS)
    assert r.json()["clubes"] == [{"club_id": club.id, "rol": "socio"}]


def test_entra_quien_no_tiene_club_y_el_superadministrador(client, db, ana):
    jefe = crear_usuario(db, "jefe", es_superadmin=True)
    crear_club(db, "ajeno", jefe)
    for usuario in (ana, jefe):
        r = canjear(client, pedir_codigo(client, usuario))
        assert r.status_code == 200
        assert r.json()["clubes"] == []
        assert r.json()["es_superadmin"] is (usuario is jefe)


def test_los_cambios_se_ven_en_la_siguiente_consulta(client, db, ana):
    club = crear_club(db, "uno", ana)
    unir(db, ana, club, "administrador")
    url = f"/api/sso/usuarios/{ana.id}"
    assert client.get(url, auth=ROBOTS).json()["clubes"]
    club.miembros[0].estado = "inactivo"
    db.commit()
    assert client.get(url, auth=ROBOTS).json()["clubes"] == []

    ana.activo = False
    db.commit()
    r = client.get(url, auth=ROBOTS)
    assert (r.status_code, r.json()) == (200, {"usuario_id": ana.id, "activo": False})


def test_quien_no_existe_es_un_200_inactivo(client):
    r = client.get("/api/sso/usuarios/999", auth=ROBOTS)
    assert (r.status_code, r.json()) == (200, {"usuario_id": 999, "activo": False})


# ==================== CANJE ====================

def test_todos_los_fallos_de_canje_responden_igual(client, db, ana):
    usado = pedir_codigo(client, ana)
    assert canjear(client, usado).status_code == 200
    respuestas = [
        canjear(client, usado),
        canjear(client, "inventado"),
        canjear(client, pedir_codigo(client, ana), redirect_uri=VUELTA + "/"),
        canjear(client, pedir_codigo(client, ana), code_verifier="otro"),
        canjear(client, pedir_codigo(client, ana), code_verifier=""),
        canjear(client, pedir_codigo(client, ana), grant_type="password"),
    ]

    caducado = pedir_codigo(client, ana)
    db.query(SsoCodigo).update({"caduca_en": datetime.now(timezone.utc) - timedelta(seconds=1)})
    db.commit()
    respuestas.append(canjear(client, caducado))

    de_baja = pedir_codigo(client, ana)
    ana.activo = False
    db.commit()
    respuestas.append(canjear(client, de_baja))

    assert {(r.status_code, r.text) for r in respuestas} == {(400, respuestas[0].text)}


def test_un_verificador_erroneo_gasta_el_codigo(client, ana):
    codigo = pedir_codigo(client, ana)
    assert canjear(client, codigo, code_verifier="otro").status_code == 400
    assert canjear(client, codigo).status_code == 400


def test_de_dos_canjes_simultaneos_solo_uno_sale_bien(client, ana):
    for _ in range(10):
        codigo = pedir_codigo(client, ana)
        salida = Barrier(2)

        def intento(_):
            otro = TestClient(app)
            salida.wait()
            return canjear(otro, codigo).status_code

        with ThreadPoolExecutor(2) as hilos:
            assert sorted(hilos.map(intento, range(2))) == [200, 400]


def test_los_codigos_caducados_se_eliminan(client, db, ana):
    pedir_codigo(client, ana)
    db.query(SsoCodigo).update({"caduca_en": datetime.now(timezone.utc) - timedelta(seconds=1)})
    db.commit()
    vigente = pedir_codigo(client, ana)
    assert [f.codigo_hash for f in db.query(SsoCodigo)] == [hashlib.sha256(vigente.encode()).hexdigest()]


# ==================== ACCESO DEL SERVIDOR DE ROBOTS ====================

def servidor(client, usuario, auth):
    codigo = pedir_codigo(client, usuario) if settings.sso_robots_client_secret else "x"
    return [
        canjear(client, codigo, auth=auth),
        client.get(f"/api/sso/usuarios/{usuario.id}", auth=auth),
        client.get("/api/sso/clubes", auth=auth),
    ]


@pytest.mark.parametrize("auth", [None, ("robots", "otro"), ("robots", ""), ("otro", SECRETO), ("robots", "contraseña")])
def test_sin_las_credenciales_de_robots_no_se_entra(client, ana, auth):
    assert [r.status_code for r in servidor(client, ana, auth)] == [401] * 3


def test_la_sesion_de_una_persona_no_vale_como_credencial(client, db):
    jefe = crear_usuario(db, "jefe", es_superadmin=True)
    assert client.get("/api/sso/clubes", headers=cabeceras(jefe)).status_code == 401


@pytest.mark.parametrize("campo, valor", [
    ("sso_robots_client_secret", ""),
    ("sso_robots_client_secret", "corto"),
    ("sso_robots_redirect_uri", ""),
])
def test_sin_configurar_se_dice(client, ana, monkeypatch, campo, valor):
    monkeypatch.setattr(settings, campo, valor)
    respuestas = [
        client.get("/api/sso/cliente", params={"client_id": "robots", "redirect_uri": ""}),
        client.post("/api/sso/autorizar", json=peticion(redirect_uri=""), headers=cabeceras(ana)),
        canjear(client, "x"),
        client.get(f"/api/sso/usuarios/{ana.id}", auth=("robots", valor)),
        client.get("/api/sso/clubes", auth=("robots", valor)),
    ]
    assert [(r.status_code, r.json()) for r in respuestas] == [(400, SIN_CONFIGURAR)] * 5


def test_ni_el_secreto_ni_los_codigos_van_al_registro(client, ana, caplog):
    caplog.set_level(logging.DEBUG)
    codigo = pedir_codigo(client, ana)
    canjear(client, codigo)
    canjear(client, codigo)
    canjear(client, codigo, code_verifier=None)
    assert "ha entrado en Robots" in caplog.text
    for reservado in (codigo, SECRETO, VERIFICADOR, ana.email):
        assert reservado not in caplog.text


# ==================== CLUBES ====================

def test_clubes_con_su_logo_publico(client, db, ana, monkeypatch):
    ruta = f"/uploads/images/{'a' * 32}.webp"
    publico = f"https://app2.cerdosvoladores.org{ruta}"
    logos = {
        "relativo": (ruta, publico),
        "interno": (f"http://backend:8000{ruta}", publico),
        "externo": ("https://example.com/logo.png", None),
        "sospechoso": ("/uploads/images/../../x", None),
        "sin-logo": (None, None),
    }
    esperados = []
    for slug, (guardado, esperado) in logos.items():
        club = crear_club(db, slug, ana)
        club.logo_url = guardado
        assert club.estado == "inactivo"
        esperados.append({"club_id": club.id, "nombre": slug, "logo_url": esperado})
    db.commit()
    r = client.get("/api/sso/clubes", auth=ROBOTS)
    assert (r.status_code, r.json()) == (200, esperados)

    monkeypatch.setattr("app.services.sso_service.MAXIMO_DE_CLUBES", 2)
    assert len(client.get("/api/sso/clubes", auth=ROBOTS).json()) == 2


# ==================== COPIAS ====================

def test_los_codigos_no_entran_en_las_copias_y_se_vacian_al_restaurar(client, db, ana):
    pedir_codigo(client, ana)
    copia = data_transfer.export_to_dict(db)
    assert "usuarios" in copia["tables"]
    assert "sso_codigos" not in copia["tables"]
    # En PostgreSQL restaurar exige ser superusuario: el de CI lo es
    data_transfer.import_from_dict(db, copia)
    assert db.query(SsoCodigo).count() == 0
