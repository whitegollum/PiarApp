"""Configurar las cámaras: asignarlas a un club, elegir de dónde salen sus fotos y quién puede hacerlo (ORI)."""
import threading
from datetime import datetime, timedelta, timezone

import pytest
from cryptography.fernet import Fernet

from app.config import settings
from app.database.db import SessionLocal
from app.models.camara import Camara
from app.services import camaras_config_service as cfg
from app.services import camaras_service as cs
from app.services import recogida_service as rs
from app.utils.errores import ReglaIncumplida
from tests.ayudas import cabeceras, crear_club, crear_usuario, unir
from tests.test_camaras import AHORA, archivada, archivos, llega

UTC = timezone.utc
SECRETA = "http://ana:SECRETO@camara.example/f?pwd=SECRETO"


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    for via in ("entrada", "recogida"):
        for numero in "12":
            (tmp_path / via / numero).mkdir(parents=True)
    monkeypatch.setattr(settings, "camaras_dir", str(tmp_path))
    monkeypatch.setattr(settings, "camaras_clave_cifrado", Fernet.generate_key().decode())
    monkeypatch.setattr(settings, "ftp_ip_publica", "203.0.113.7")
    return tmp_path


@pytest.fixture
def club(db):
    return crear_club(db, "ranchito", crear_usuario(db, "dueno"))


@pytest.fixture
def camara(db, raiz, club):
    return cfg.dar_de_alta(db, 1, "ranchito", "Pista")


@pytest.fixture
def admin(db, club):
    usuario = crear_usuario(db, "admin")
    unir(db, usuario, club, "administrador")
    return cabeceras(usuario)


@pytest.fixture
def jefe(db):
    return cabeceras(crear_usuario(db, "jefe", es_superadmin=True))


def lista(club):
    return f"/api/clubes/{club.id}/camaras"


def una(club, numero=1):
    return f"{lista(club)}/{numero}"


def nueva(**datos):
    return {"numero": 2, "nombre": "Cielo", "origen": "ftp", **datos}


# ==================== VER ====================

def test_el_administrador_ve_sus_camaras_con_su_origen(client, db, club, camara, admin):
    """ORI-6, ORI-10. Comparación exacta: que no se cuele la dirección."""
    db.query(Camara).update({Camara.ultima_imagen_en: AHORA})
    db.commit()
    cfg.editar(db, camara, url=SECRETA, origen="http")
    cfg.dar_de_alta(db, 2, "ranchito", "Cielo", origen="desactivada")
    antes = datetime.now(UTC)
    r = client.get(lista(club), headers=admin)
    datos = r.json()
    assert "SECRETO" not in r.text
    ahora = datetime.fromisoformat(datos.pop("ahora").replace("Z", "+00:00"))
    assert antes <= ahora <= datetime.now(UTC)
    vista = datetime.fromisoformat(datos["camaras"][0].pop("ultima_imagen_en").replace("Z", "+00:00"))
    assert vista == AHORA
    comun = {"recogida_intento_en": None, "recogida_error": None}
    ftp = {"servidor": "203.0.113.7", "puerto": 21}
    assert datos == {"zona_horaria": "Europe/Madrid", "libres": [], "camaras": [
        {"numero": 1, "nombre": "Pista", "origen": "http", "tiene_url": True, "servidor": "camara.example",
         "ftp": {**ftp, "usuario": "camara1", "carpeta": "/1"}, **comun},
        {"numero": 2, "nombre": "Cielo", "origen": "desactivada", "tiene_url": False, "servidor": None,
         "ultima_imagen_en": None, "ftp": {**ftp, "usuario": "camara2", "carpeta": "/2"}, **comun},
    ]}


def test_los_numeros_libres_solo_los_ve_un_superadministrador(client, db, raiz, club, camara, admin, jefe, monkeypatch):
    """ORI-11, ORI-12, ORI-17."""
    for s in range(3):
        llega(raiz, AHORA + timedelta(minutes=s), numero=2)
    (raiz / "entrada" / "2" / "a-medias.parcial").write_bytes(b"x")
    assert client.get(lista(club), headers=admin).json()["libres"] == []
    libre = {"numero": 2, "fotos_esperando": 3,
             "ftp": {"servidor": "203.0.113.7", "puerto": 21, "usuario": "camara2", "carpeta": "/2"}}
    assert client.get(lista(club), headers=jefe).json()["libres"] == [libre]
    monkeypatch.setattr(settings, "ftp_ip_publica", "")
    assert client.get(lista(club), headers=jefe).json()["libres"][0]["ftp"]["servidor"] is None
    for carpeta in ("", str(raiz / "no-montada")):
        monkeypatch.setattr(settings, "camaras_dir", carpeta)
        r = client.get(lista(club), headers=jefe)
        assert r.status_code == 200 and r.json()["libres"] == [] and len(r.json()["camaras"]) == 1
        assert client.post(lista(club), json=nueva(), headers=jefe).status_code == 400


def test_un_socio_no_ve_ni_cambia_la_configuracion(client, db, club, camara):
    """ORI-14."""
    socio = crear_usuario(db, "socio")
    unir(db, socio, club)
    h = cabeceras(socio)
    assert client.get(lista(club), headers=h).status_code == 403
    assert client.put(una(club), json={"origen": "desactivada"}, headers=h).status_code == 403
    assert client.post(lista(club), json=nueva(), headers=h).status_code == 403
    assert client.put(una(club), json={"origen": "desactivada"}).status_code == 401
    assert client.post(lista(club), json=nueva()).status_code == 401
    db.expire_all()
    assert camara.origen == "ftp" and db.query(Camara).count() == 1


# ==================== CAMBIAR ====================

def test_cambiar_de_origen_y_quitar_la_direccion(client, db, club, camara, admin):
    """ORI-2, ORI-5, ORI-13, CAM-39."""
    def pon(**datos):
        r = client.put(una(club), json=datos, headers=admin)
        assert "SECRETO" not in r.text
        db.expire_all()
        return r.status_code, r.json()

    # Sin dirección no cambia nada, tampoco el nombre que iba en la misma petición (ORI-4)
    assert pon(origen="http", nombre="Otra")[0] == 400
    assert (camara.origen, camara.nombre) == ("ftp", "Pista")
    estado, r = pon(origen="http", url=f" {SECRETA} ", nombre=" Pista norte ")
    assert estado == 200 and (r["origen"], r["servidor"], r["nombre"]) == ("http", "camara.example", "Pista norte")
    assert "SECRETO" not in camara.url_recogida and rs.descifrar(camara.url_recogida) == SECRETA

    estado, r = pon(url="")
    assert estado == 400 and "otro origen" in r["detail"] and camara.url_recogida
    for origen in ("ftp", "desactivada"):
        assert pon(origen=origen)[1]["servidor"] == "camara.example"
    assert pon(origen="http")[1]["origen"] == "http", "Con la dirección guardada no hace falta repetirla"
    assert pon(origen="ftp", url="")[1]["tiene_url"] is False
    assert pon(nombre="Pista")[1]["origen"] == "ftp"


def test_un_resultado_antiguo_no_se_ensena_como_nuevo(db, camara):
    def apunta():
        camara.recogida_error, camara.recogida_intento_en = "algo", AHORA
        db.commit()
    cfg.editar(db, camara, url="http://una.example/", origen="http")
    apunta()
    cfg.editar(db, camara, nombre="X", origen="http")
    assert camara.recogida_error == "algo", "Sin cambiar nada de la recogida, se conserva"
    cfg.editar(db, camara, url="http://otra.example/")
    assert camara.recogida_error is None and camara.recogida_intento_en is None
    apunta()
    cfg.editar(db, camara, origen="ftp")
    cfg.editar(db, camara, origen="http")
    assert camara.recogida_error is None and camara.recogida_intento_en is None


def test_desactivada_no_la_ven_los_socios_y_al_volver_sigue_todo(client, db, raiz, club, camara, admin):
    """ORI-7, ORI-8."""
    llega(raiz, AHORA)
    cs.archivar(db)
    socio = crear_usuario(db, "socio")
    unir(db, socio, club)
    h = cabeceras(socio)

    def ve():
        return ([c["numero"] for c in client.get(f"{lista(club)}/ultimas", headers=h).json()["camaras"]],
                client.get(f"{una(club)}/imagen", headers=h).status_code)

    assert ve() == ([1], 200)
    assert client.put(una(club), json={"origen": "desactivada"}, headers=admin).status_code == 200
    assert ve() == ([], 404)
    assert len(archivos(raiz)) == 1
    assert client.put(una(club), json={"origen": "ftp"}, headers=admin).status_code == 200
    assert ve() == ([1], 200)


@pytest.mark.parametrize("datos", [{"origen": "rtsp"}, {"nombre": "  "}, {"nombre": "x" * 101}, {"url": ["http://SECRETO/"]}])
def test_datos_que_no_valen(client, db, club, camara, admin, jefe, datos):
    for r in (client.put(una(club), json=datos, headers=admin),
              client.post(lista(club), json=nueva(**datos), headers=jefe)):
        assert r.status_code == 422 and "SECRETO" not in r.text
    db.expire_all()
    assert (camara.nombre, camara.origen, db.query(Camara).count()) == ("Pista", "ftp", 1)


def test_si_falta_un_campo_el_error_no_repite_la_direccion(client, club, raiz, jefe):
    """El error de FastAPI para un campo que falta incluye el cuerpo entero."""
    r = client.post(lista(club), json={"numero": 2, "url": SECRETA}, headers=jefe)
    assert r.status_code == 422 and "SECRETO" not in r.text
    assert {e["loc"][-1] for e in r.json()["detail"]} == {"nombre", "origen"}


def test_la_camara_de_otro_club_no_existe(client, db, club, camara, admin):
    crear_club(db, "otro", crear_usuario(db, "otra"))
    cfg.dar_de_alta(db, 2, "otro", "Ajena")
    assert [c["numero"] for c in client.get(lista(club), headers=admin).json()["camaras"]] == [1]
    assert client.put(una(club, 2), json={"origen": "desactivada"}, headers=admin).status_code == 404
    assert client.post(f"{una(club, 2)}/recogida/probar", json={"url": "http://c.example/"}, headers=admin).status_code == 404
    assert client.put(una(club, 3), json={"origen": "ftp"}, headers=admin).status_code == 422
    assert db.query(Camara).filter(Camara.numero == 2).one().origen == "ftp"


def test_se_puede_probar_estando_desactivada(client, db, club, camara, admin, monkeypatch):
    cfg.editar(db, camara, url="http://c.example/", origen="desactivada")
    monkeypatch.setattr(rs, "descargar", lambda url: b"foto")
    assert client.post(f"{una(club)}/recogida/probar", json={}, headers=admin).json()["valida"]


def test_la_ruta_antigua_ya_no_existe(client, club, camara, admin):
    assert client.put(f"{una(club)}/recogida", json={"activa": True}, headers=admin).status_code == 404


# ==================== ASIGNAR ====================

@pytest.mark.parametrize("origen, archivadas", [("ftp", 3), ("desactivada", 0), ("http", 0)])
def test_asignar_un_numero_con_fotos_esperando(client, db, raiz, club, camara, jefe, origen, archivadas):
    """ORI-11."""
    for m in range(3):
        llega(raiz, AHORA + timedelta(minutes=m), numero=2)
    r = client.post(lista(club), json=nueva(origen=origen, url=SECRETA if origen == "http" else None), headers=jefe)
    assert r.status_code == 201 and "SECRETO" not in r.text
    assert (r.json()["numero"], r.json()["nombre"], r.json()["origen"]) == (2, "Cielo", origen)
    assert cs.archivar(db) == archivadas
    assert archivos(raiz, "entrada") == []


def test_un_administrador_del_club_no_puede_asignarse_un_numero(client, db, club, camara, admin):
    """ORI-12."""
    assert client.post(lista(club), json=nueva(), headers=admin).status_code == 403
    assert db.query(Camara).count() == 1


def test_asignar_lo_que_no_se_puede(client, db, raiz, club, camara, jefe):
    def asigna(club_id=club.id, **datos):
        return client.post(f"/api/clubes/{club_id}/camaras", json=nueva(**datos), headers=jefe)

    assert asigna(numero=1).status_code == 409
    assert asigna(numero=3).status_code == 422
    assert asigna(origen="http").status_code == 400
    assert asigna(club_id=9999).status_code == 404
    r = asigna(origen="http", url="rtsp://ana:SECRETO@c.example/")
    assert r.status_code == 422 and "SECRETO" not in r.text
    archivada(raiz, AHORA, numero=2)
    r = asigna()
    assert r.status_code == 400 and "--conservar-imagenes" in r.json()["detail"]
    assert db.query(Camara).count() == 1


def test_dos_personas_asignan_el_mismo_numero_a_la_vez(db, raiz, club, monkeypatch):
    """Las dos lo ven libre: decide la base de datos."""
    las_dos, resultados = threading.Barrier(2, timeout=10), []
    mirar = cs.imagenes_archivadas
    monkeypatch.setattr(cs, "imagenes_archivadas", lambda n: las_dos.wait() is None or mirar(n))

    def asigna(nombre):
        with SessionLocal() as otra:
            try:
                cfg.dar_de_alta(otra, 2, "ranchito", nombre)
                resultados.append("asignada")
            except cfg.NumeroOcupado:
                resultados.append("ocupada")

    hilos = [threading.Thread(target=asigna, args=(n,)) for n in ("A", "B")]
    for h in hilos:
        h.start()
    for h in hilos:
        h.join()
    assert sorted(resultados) == ["asignada", "ocupada"]
    assert db.query(Camara).count() == 1


def test_no_se_ven_los_videos_de_quien_la_tuvo_antes(db, raiz, club):
    video = cs.carpeta_animaciones(2) / "dia.mp4"
    video.parent.mkdir(parents=True)
    video.write_bytes(b"x")
    cfg.dar_de_alta(db, 2, "ranchito", "Cielo")
    assert not video.exists()


def test_editar_sin_direccion_no_deja_la_ficha_a_medias(db, camara):
    with pytest.raises(ReglaIncumplida):
        cfg.editar(db, camara, nombre="Otra", origen="http")
    assert not db.dirty
