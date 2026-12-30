"""Recogida por URL: descarga protegida, tarea y configuración. Contra servidores HTTP locales de verdad."""
import base64
import io
import json
import logging
import re
import socket
import ssl
import threading
import time
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from cryptography import x509
from cryptography.fernet import Fernet
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.x509.oid import NameOID
from PIL import Image

from app.config import settings
from app.database.db import engine
from app.models.camara import Camara
from app.services import camaras_service as cs
from app.services import data_transfer
from app.services import recogida_service as rs
from app.services.scheduler_service import SchedulerService
from app.utils.errores import ReglaIncumplida
from tests.ayudas import cabeceras, crear_club, crear_usuario, unir

UTC = timezone.utc
AHORA = datetime(2026, 12, 30, 12, 0, tzinfo=UTC)


def _jpeg() -> bytes:
    datos = io.BytesIO()
    Image.effect_noise((320, 240), 40).convert("RGB").save(datos, "JPEG")
    return datos.getvalue()


JPEG = _jpeg()


class Camara_(BaseHTTPRequestHandler):
    """Una cámara de pega. La ruta decide cómo se porta."""

    def log_message(self, *_):
        pass

    def responde(self, estado=200, datos=JPEG, **cabeceras):
        self.send_response(estado)
        for k, v in cabeceras.items():
            self.send_header(k.replace("_", "-"), v)
        self.send_header("Content-Length", str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def do_GET(self):
        self.server.peticiones.append((self.path, dict(self.headers)))
        ruta, auth = self.path.split("?")[0], self.headers.get("Authorization", "")
        try:
            if ruta == "/foto.jpg":
                self.responde()
            elif ruta == "/basica":
                bien = auth == "Basic " + base64.b64encode("ana:cla ve".encode()).decode()
                self.responde() if bien else self.responde(401, b"", WWW_Authenticate='Basic realm="c"')
            elif ruta == "/digest":
                bien = auth.startswith("Digest ") and 'username="ana"' in auth
                self.responde() if bien else self.responde(
                    401, b"", WWW_Authenticate='Digest realm="c", nonce="abc", qop="auth", algorithm=MD5')
            elif ruta == "/redirige":
                self.responde(302, b"", Location="/foto.jpg")
            elif ruta == "/grande":
                self.responde(datos=JPEG + b"\0" * cs.MAX_BYTES)
            elif ruta == "/html":
                self.responde(datos=b"<html>")
            elif ruta == "/cortada":
                self.responde(datos=JPEG[:2000])
            elif ruta == "/callada":
                time.sleep(3)
            elif ruta in ("/goteo", "/goteo-cabeceras"):
                if ruta == "/goteo":
                    self.send_response(200)
                    self.send_header("Content-Length", "100000")
                    self.end_headers()
                else:
                    self.wfile.write(b"HTTP/1.1 200 OK\r\nX-Lenta: ")
                for _ in range(40):
                    self.wfile.write(b"a")
                    self.wfile.flush()
                    time.sleep(0.1)
            else:
                self.responde(404, b"")
        except OSError:
            pass  # El cliente ha cortado


@pytest.fixture
def camara_web():
    servidor = ThreadingHTTPServer(("127.0.0.1", 0), Camara_)
    servidor.daemon_threads = True
    servidor.block_on_close = False
    servidor.peticiones = []
    threading.Thread(target=servidor.serve_forever, daemon=True).start()
    servidor.url = f"http://127.0.0.1:{servidor.server_port}"
    yield servidor
    servidor.shutdown()
    servidor.server_close()


@pytest.fixture
def local(monkeypatch):
    """La cámara de pega está en este equipo: se autoriza como se haría con una VPN."""
    monkeypatch.setattr(settings, "camaras_redes_permitidas", "127.0.0.0/8")


@pytest.fixture
def raiz(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "camaras_dir", str(tmp_path))
    monkeypatch.setattr(settings, "camaras_clave_cifrado", Fernet.generate_key().decode())
    monkeypatch.setattr(rs, "MIN_LIBRE", 0)
    return tmp_path


@pytest.fixture
def club(db):
    return crear_club(db, "ranchito", crear_usuario(db, "dueno"))


@pytest.fixture
def camara(db, raiz, club):
    return cs.dar_de_alta(db, 1, "ranchito", "Pista")


@pytest.fixture
def admin(db, club):
    admin = crear_usuario(db, "admin")
    unir(db, admin, club, "administrador")
    return cabeceras(admin)


# ==================== DESCARGA ====================

@pytest.mark.parametrize("ruta, cuenta", [
    ("/foto.jpg", ""), ("/foto.jpg?user=ana&pwd=x", ""), ("/basica", "ana:cla%20ve@"), ("/digest", "ana:clave@")])
def test_formas_de_entrar_en_la_camara(camara_web, local, ruta, cuenta):
    """CAM-38."""
    assert rs.descargar(camara_web.url.replace("//", f"//{cuenta}") + ruta) == JPEG
    assert camara_web.peticiones[0][0] == ruta
    assert "Authorization" not in camara_web.peticiones[0][1]


@pytest.mark.parametrize("ruta, motivo", [
    ("/basica", "pide usuario y clave"), ("/redirige", "envía a otra dirección"), ("/grande", "más de 5 MB"),
    ("/html", "no es una imagen"), ("/cortada", "no es una imagen"), ("/no-existe", "error 404")])
def test_lo_que_no_vale(camara_web, local, ruta, motivo):
    """CAM-37, CAM-40: las redirecciones no se siguen."""
    with pytest.raises(rs.ErrorRecogida, match=motivo):
        rs.descargar(camara_web.url + ruta)
    assert len(camara_web.peticiones) == 1


def test_clave_equivocada(camara_web, local):
    with pytest.raises(rs.ErrorRecogida, match="rechaza el usuario o la clave"):
        rs.descargar(camara_web.url.replace("//", "//ana:mal@") + "/basica")


@pytest.mark.parametrize("ruta", ["/callada", "/goteo", "/goteo-cabeceras"])
def test_una_camara_lenta_se_corta(camara_web, local, monkeypatch, ruta):
    """CAM-41: también si envía de poco en poco, y aunque sean las cabeceras."""
    monkeypatch.setattr(rs, "PLAZO", 0.6)
    inicio = time.monotonic()
    with pytest.raises(rs.ErrorRecogida, match="no responde a tiempo"):
        rs.descargar(camara_web.url + ruta)
    assert time.monotonic() - inicio < 2


def test_nadie_escucha(local):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        puerto = s.getsockname()[1]
    with pytest.raises(rs.ErrorRecogida, match="No se puede conectar"):
        rs.descargar(f"http://127.0.0.1:{puerto}/foto.jpg")


@pytest.mark.parametrize("servidor", [
    "127.0.0.1", "localhost", "0.0.0.0", "10.0.0.1", "172.17.0.1", "192.168.1.1", "169.254.169.254", "100.64.0.1",
    "[::1]", "[::ffff:127.0.0.1]", "[fd00::1]", "[fe80::1]", "[64:ff9b::7f00:1]", "[2002:7f00:1::]", "224.0.0.1"])
def test_las_direcciones_internas_no_se_usan(camara_web, servidor):
    """CAM-40."""
    with pytest.raises(rs.ErrorRecogida, match="red interna|No se encuentra"):
        rs.descargar(f"http://{servidor}:{camara_web.server_port}/foto.jpg")
    assert camara_web.peticiones == []


def test_una_red_autorizada_vale_en_sus_dos_escrituras():
    vpn = [rs.ipaddress.ip_network("10.8.0.0/24")]
    for ip, vale in (("10.8.0.5", True), ("::ffff:10.8.0.5", True), ("10.8.1.5", False), ("::ffff:10.8.1.5", False)):
        assert rs.ip_permitida(ip, vpn) is vale


def _resuelve(monkeypatch, *ips):
    veces = []

    def falso(host, puerto, **_):
        veces.append(host)
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", (ip, puerto)) for ip in ips]

    monkeypatch.setattr(rs.socket, "getaddrinfo", falso)
    return veces


def test_un_nombre_con_alguna_direccion_interna_no_vale(camara_web, monkeypatch):
    """CAM-40."""
    _resuelve(monkeypatch, "93.184.216.34", "127.0.0.1")
    with pytest.raises(rs.ErrorRecogida, match="red interna"):
        rs.descargar(f"http://camara.example:{camara_web.server_port}/foto.jpg")
    assert camara_web.peticiones == []


def test_se_conecta_a_la_direccion_comprobada(camara_web, monkeypatch, local):
    """CAM-40: si volviera a resolver el nombre, la segunda respuesta podría ser otra."""
    veces = _resuelve(monkeypatch, "127.0.0.1")
    conectadas = []
    conectar = rs.httpcore.SyncBackend.connect_tcp
    monkeypatch.setattr(rs.httpcore.SyncBackend, "connect_tcp",
                        lambda self, host, *a, **k: conectadas.append(host) or conectar(self, host, *a, **k))
    monkeypatch.setattr(socket, "create_connection", _crear_conexion_directa)
    assert rs.descargar(f"http://camara.example:{camara_web.server_port}/foto.jpg") == JPEG
    assert veces == ["camara.example"] and conectadas == ["127.0.0.1"]
    assert camara_web.peticiones[0][1]["Host"] == f"camara.example:{camara_web.server_port}"


def _crear_conexion_directa(direccion, timeout=None, source_address=None):
    """La de Python resuelve también las direcciones numéricas: aquí se evita para contar solo la nuestra."""
    s = socket.socket()
    s.settimeout(timeout)
    s.connect(direccion)
    return s


def test_si_una_direccion_falla_prueba_la_siguiente(camara_web, monkeypatch):
    """El servidor puede no tener IPv6 y la cámara sí."""
    monkeypatch.setattr(settings, "camaras_redes_permitidas", "127.0.0.0/8, ::1/128")
    _resuelve(monkeypatch, "127.0.0.9", "127.0.0.1")
    conectar = rs.httpcore.SyncBackend.connect_tcp

    def falla_la_primera(self, host, *a, **k):
        if host == "127.0.0.9":
            raise rs.httpcore.ConnectError("sin ruta")
        monkeypatch.setattr(socket, "create_connection", _crear_conexion_directa)
        return conectar(self, host, *a, **k)

    monkeypatch.setattr(rs.httpcore.SyncBackend, "connect_tcp", falla_la_primera)
    assert rs.descargar(f"http://camara.example:{camara_web.server_port}/foto.jpg") == JPEG


def test_https_exige_un_certificado_valido(camara_web, local, tmp_path, monkeypatch):
    clave = ec.generate_private_key(ec.SECP256R1())
    nombre = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "camara.example")])
    hoy = datetime.now(UTC)
    certificado = (
        x509.CertificateBuilder().subject_name(nombre).issuer_name(nombre).public_key(clave.public_key())
        .serial_number(1).not_valid_before(hoy - timedelta(days=1)).not_valid_after(hoy + timedelta(days=1))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName("camara.example")]), critical=False)
        .add_extension(x509.BasicConstraints(ca=True, path_length=None), critical=True)
        .sign(clave, hashes.SHA256()))
    pem = tmp_path / "c.pem"
    pem.write_bytes(certificado.public_bytes(serialization.Encoding.PEM) + clave.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    servidor = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    servidor.load_cert_chain(pem)
    camara_web.socket = servidor.wrap_socket(camara_web.socket, server_side=True)
    puerto = camara_web.server_port

    _resuelve(monkeypatch, "127.0.0.1")
    monkeypatch.setattr(socket, "create_connection", _crear_conexion_directa)
    with pytest.raises(rs.ErrorRecogida, match="certificado"):
        rs.descargar(f"https://camara.example:{puerto}/foto.jpg")
    # Si fuera de confianza valdría, pero solo para su nombre
    monkeypatch.setattr(rs.httpx, "create_ssl_context", lambda **_: ssl.create_default_context(cafile=str(pem)))
    assert rs.descargar(f"https://camara.example:{puerto}/foto.jpg") == JPEG
    with pytest.raises(rs.ErrorRecogida, match="certificado"):
        rs.descargar(f"https://otra.example:{puerto}/foto.jpg")


# ==================== TAREA ====================

def activa(db, camara, url):
    rs.configurar(db, camara, url, True)


def test_recoge_archiva_y_anota(db, camara, camara_web, local):
    """CAM-36: pasa por el mismo archivado que las del FTP."""
    activa(db, camara, camara_web.url + "/foto.jpg")
    assert rs.recoger(db, AHORA) == 1
    assert cs.archivar(db) == 1
    assert cs.ruta_archivo(1, AHORA).read_bytes() == JPEG
    db.refresh(camara)
    assert camara.recogida_intento_en.replace(tzinfo=UTC) == AHORA and camara.recogida_error is None
    assert list(cs.carpeta_recogida(1).iterdir()) == []


def test_si_se_pasa_a_ftp_con_una_foto_en_camino_se_descarta(db, camara, monkeypatch):
    """ORI-3."""
    activa(db, camara, "http://c.example/")

    def cambia_mientras_tanto(_):
        from app.database.db import SessionLocal
        with SessionLocal() as otra:
            rs.configurar(otra, otra.query(Camara).one(), None, False)
        return JPEG

    monkeypatch.setattr(rs, "descargar", cambia_mientras_tanto)
    assert rs.recoger(db, AHORA) == 1
    assert cs.archivar(db) == 0
    assert list(cs.carpeta_recogida(1).iterdir()) == [] and cs.imagenes_archivadas(1) == {}


def test_la_recogida_decide_el_origen(db, camara):
    """ORI-1, ORI-4, ORI-5."""
    with pytest.raises(ReglaIncumplida):
        rs.configurar(db, camara, None, True)
    db.rollback()
    assert db.query(Camara).one().origen == "ftp"
    rs.configurar(db, camara, "http://c.example/", None)
    assert camara.origen == "ftp", "Guardar la dirección no cambia el origen"
    rs.configurar(db, camara, None, True)
    assert camara.origen == "http"
    rs.configurar(db, camara, None, False)
    assert camara.origen == "ftp" and rs.servidor(camara) == "c.example"
    rs.configurar(db, camara, None, True)
    rs.configurar(db, camara, "", None)
    assert camara.origen == "ftp" and camara.url_recogida is None


def test_una_que_falla_no_retrasa_a_la_otra(db, camara, camara_web, local, monkeypatch, caplog):
    """CAM-41."""
    caplog.set_level(logging.INFO)
    monkeypatch.setattr(rs, "PLAZO", 1)
    otra = cs.dar_de_alta(db, 2, "ranchito", "Cielo")
    activa(db, camara, camara_web.url + "/callada")
    activa(db, otra, camara_web.url + "/foto.jpg")
    inicio = time.monotonic()
    for minuto in range(2):
        assert rs.recoger(db, AHORA + timedelta(minutes=minuto)) == 1
    assert time.monotonic() - inicio < 4
    db.refresh(camara)
    db.refresh(otra)
    assert camara.recogida_error == "La cámara no responde a tiempo" and otra.recogida_error is None
    assert caplog.text.count("recogida sin imagen") == 1, "Solo se anota el cambio"
    rs.configurar(db, camara, None, True)
    db.query(Camara).filter(Camara.numero == 1).update({Camara.url_recogida: rs.cifrar(camara_web.url + "/foto.jpg")})
    db.commit()
    rs.recoger(db, AHORA + timedelta(minutes=2))
    assert "Cámara 1: la recogida vuelve a funcionar" in caplog.text


def test_se_piden_a_la_vez(db, camara, monkeypatch):
    """CAM-41: ninguna termina hasta que las dos han empezado."""
    activa(db, camara, "http://una.example/")
    activa(db, cs.dar_de_alta(db, 2, "ranchito", "Cielo"), "http://otra.example/")
    las_dos = threading.Barrier(2, timeout=5)
    monkeypatch.setattr(rs, "descargar", lambda url: las_dos.wait() is None or JPEG)
    assert rs.recoger(db, AHORA) == 2


def test_solo_las_activas(db, camara, camara_web, local):
    activa(db, camara, camara_web.url + "/foto.jpg")
    rs.configurar(db, camara, None, False)
    assert rs.recoger(db, AHORA) == 0
    rs.configurar(db, camara, None, True)
    camara.origen = "desactivada"
    db.commit()
    assert rs.recoger(db, AHORA) == 0
    assert camara_web.peticiones == []


def test_sin_espacio_no_se_pide(db, camara, camara_web, local, monkeypatch):
    activa(db, camara, camara_web.url + "/foto.jpg")
    monkeypatch.setattr(rs, "MIN_LIBRE", 10**18)
    assert rs.recoger(db, AHORA) == 0
    db.refresh(camara)
    assert "poco espacio" in camara.recogida_error
    assert camara_web.peticiones == []


def test_un_resultado_atrasado_no_se_apunta_a_la_url_nueva(db, camara, monkeypatch):
    activa(db, camara, "http://vieja.example/")

    def cambia_mientras_tanto(_):
        from app.database.db import SessionLocal
        with SessionLocal() as otra:
            otra.query(Camara).update({Camara.url_recogida: rs.cifrar("http://nueva.example/")})
            otra.commit()
        raise rs.ErrorRecogida("fallo de la vieja")

    monkeypatch.setattr(rs, "descargar", cambia_mientras_tanto)
    rs.recoger(db, AHORA)
    db.refresh(camara)
    assert camara.recogida_error is None and camara.recogida_intento_en is None


def test_la_url_no_sale_en_los_registros(db, camara, camara_web, local, caplog):
    """CAM-39: ni siquiera con un fallo inesperado."""
    caplog.set_level(logging.INFO)
    secreta = camara_web.url.replace("//", "//ana:SECRETO@")
    for ruta in ("/foto.jpg?pwd=SECRETO", "/no-existe?pwd=SECRETO", "/basica"):
        activa(db, camara, secreta + ruta)
        rs.recoger(db, AHORA)
    with pytest.MonkeyPatch.context() as m:
        m.setattr(rs, "descargar", lambda url: 1 / 0 if url else None)
        rs.recoger(db, AHORA)
    assert "ZeroDivisionError" in caplog.text
    assert "SECRETO" not in caplog.text and "pwd" not in caplog.text


def test_se_programa_cada_minuto(monkeypatch):
    llamadas = []
    monkeypatch.setattr(rs, "recoger", lambda db: llamadas.append(1))
    SchedulerService._job_recoger_camaras()
    assert llamadas == [1]


# ==================== CONFIGURACIÓN ====================

def url_de(club, resto="", numero=1):
    return f"/api/clubes/{club.id}/camaras/{numero}/recogida{resto}"


def test_poner_cambiar_activar_y_quitar(client, db, club, camara, admin):
    """CAM-35, CAM-39."""
    lista = f"/api/clubes/{club.id}/camaras"
    inicial = {"numero": 1, "nombre": "Pista", "tiene_url": False, "servidor": None,
               "recogida_activa": False, "recogida_intento_en": None, "recogida_error": None}
    assert client.get(lista, headers=admin).json() == [inicial]

    r = client.put(url_de(club), json={"url": " http://ana:SECRETO@camara.example/f?pwd=SECRETO ", "activa": True}, headers=admin)
    assert r.status_code == 200 and "SECRETO" not in r.text
    assert r.json() == {**inicial, "tiene_url": True, "servidor": "camara.example", "recogida_activa": True}
    db.expire_all()
    assert "SECRETO" not in camara.url_recogida and "camara" not in camara.url_recogida
    assert rs.descifrar(camara.url_recogida) == "http://ana:SECRETO@camara.example/f?pwd=SECRETO"

    # Sin URL en la petición, se conserva
    r = client.put(url_de(club), json={"activa": False}, headers=admin).json()
    assert r["servidor"] == "camara.example" and not r["recogida_activa"]
    camara.recogida_error, camara.recogida_intento_en = "algo", AHORA
    db.commit()
    assert client.get(lista, headers=admin).json()[0]["recogida_intento_en"] in ("2026-12-30T12:00:00Z", "2026-12-30T12:00:00+00:00")
    r = client.put(url_de(club), json={"url": "https://otra.example/"}, headers=admin).json()
    assert r["servidor"] == "otra.example" and r["recogida_error"] is None
    client.put(url_de(club), json={"activa": True}, headers=admin)
    assert client.put(url_de(club), json={"url": ""}, headers=admin).json() == inicial


@pytest.mark.parametrize("mala", ["rtsp://ana:SECRETO@c.example/", "ana:SECRETO@c.example", "http://", "file:///etc/passwd",
                                  "http://c.example:SECRETO/", "http://c.example/" + "SECRETO" * 400])
@pytest.mark.parametrize("resto, metodo", [("", "PUT"), ("/probar", "POST")])
def test_direcciones_que_no_valen(client, db, club, camara, admin, mala, resto, metodo):
    r = client.request(metodo, url_de(club, resto), json={"url": mala}, headers=admin)
    assert r.status_code == 422 and isinstance(r.json()["detail"], str)
    assert "SECRETO" not in r.text
    db.expire_all()
    assert camara.url_recogida is None


def test_sin_clave_de_cifrado_no_se_guarda(client, db, club, camara, admin, monkeypatch):
    for clave in ("", "no-es-una-clave"):
        monkeypatch.setattr(settings, "camaras_clave_cifrado", clave)
        r = client.put(url_de(club), json={"url": "http://c.example/"}, headers=admin)
        assert r.status_code == 400 and "CAMARAS_CLAVE_CIFRADO" in r.json()["detail"]


def test_si_cambia_la_clave_de_cifrado_se_explica(client, db, club, camara, admin, monkeypatch):
    activa(db, camara, "http://c.example/")
    monkeypatch.setattr(settings, "camaras_clave_cifrado", Fernet.generate_key().decode())
    fila = client.get(f"/api/clubes/{club.id}/camaras", headers=admin).json()[0]
    assert fila["tiene_url"] and fila["servidor"] is None
    rs.recoger(db, AHORA)
    db.refresh(camara)
    assert "vuelve a escribirla" in camara.recogida_error


def test_activar_o_probar_sin_direccion(client, club, camara, admin):
    assert client.put(url_de(club), json={"activa": True}, headers=admin).status_code == 400
    assert client.post(url_de(club, "/probar"), json={}, headers=admin).status_code == 400


def test_probar(client, db, club, camara, admin, camara_web, local):
    """CAM-37: dice si vale, sin enseñar la imagen ni guardar nada."""
    probar = url_de(club, "/probar")
    r = client.post(probar, json={"url": camara_web.url + "/foto.jpg"}, headers=admin)
    assert r.json() == {"valida": True, "bytes": len(JPEG), "motivo": None}
    r = client.post(probar, json={"url": camara_web.url + "/html"}, headers=admin)
    assert r.json() == {"valida": False, "bytes": None, "motivo": "Lo que devuelve la cámara no es una imagen JPEG válida"}
    db.expire_all()
    assert camara.url_recogida is None
    activa(db, camara, camara_web.url + "/foto.jpg")
    assert client.post(probar, json={}, headers=admin).json()["valida"]


def test_probar_no_retiene_la_base_de_datos(client, club, camara, admin, monkeypatch):
    if not hasattr(engine.pool, "checkedout"):
        pytest.skip("Este motor no reserva conexiones")
    abiertas = []
    monkeypatch.setattr(rs, "descargar", lambda url: abiertas.append(engine.pool.checkedout()) or JPEG)
    ruta = url_de(club, "/probar")
    antes = engine.pool.checkedout()
    assert client.post(ruta, json={"url": "http://c.example/"}, headers=admin).json()["valida"]
    assert abiertas == [antes]


def test_la_camara_de_otro_club_no_existe(client, db, club, camara, admin):
    otro = crear_club(db, "otro", crear_usuario(db, "otra"))
    cs.dar_de_alta(db, 2, "otro", "Ajena")
    assert [c["numero"] for c in client.get(f"/api/clubes/{club.id}/camaras", headers=admin).json()] == [1]
    assert client.put(url_de(club, numero=2), json={"url": "http://c.example/"}, headers=admin).status_code == 404
    assert client.post(url_de(club, "/probar", 2), json={"url": "http://c.example/"}, headers=admin).status_code == 404


def test_en_la_copia_va_cifrada(db, camara):
    activa(db, camara, "http://ana:SECRETO@c.example/")
    copia = json.dumps(data_transfer.export_to_dict(db))
    assert "SECRETO" not in copia
    data_transfer.import_from_dict(db, json.loads(copia))
    assert rs.descifrar(db.query(Camara).one().url_recogida) == "http://ana:SECRETO@c.example/"


def test_una_copia_anterior_se_puede_restaurar(db, camara):
    copia = json.loads(json.dumps(data_transfer.export_to_dict(db)))
    for fila in copia["tables"]["camaras"]:
        for campo in [c for c in fila if re.search("recogida", c)]:
            del fila[campo]
    data_transfer.import_from_dict(db, copia)
    assert db.query(Camara).one().origen == "ftp"
