"""Correos: textos escapados, fallos que se ven y registros sin direcciones."""
import logging
import smtplib
import socket

import pytest

from app.models.invitacion import Invitacion
from app.models.system_config import SystemConfig
from app.services import email_service
from app.services.email_service import EmailService
from tests.ayudas import cabeceras, crear_club, crear_usuario, unir


class ServidorFalso:
    """Hace de servidor SMTP: guarda lo enviado o falla como se le pida."""

    def __init__(self):
        self.enviados, self.conexiones, self.error, self.rechazados = [], 0, None, set()

    def __call__(self, servidor, puerto, timeout=None):
        assert timeout, "sin tiempo límite, un servidor que no contesta bloquea la petición"
        self.conexiones += 1
        if self.error:
            raise self.error
        return self

    def __enter__(self):
        return self

    def __exit__(self, *_):
        return False

    def starttls(self, **_):
        pass

    def login(self, *_):
        pass

    def send_message(self, mensaje):
        if mensaje["To"] in self.rechazados:
            raise smtplib.SMTPRecipientsRefused({mensaje["To"]: (550, b"no existe")})
        self.enviados.append(mensaje)

    def html(self, n=-1):
        return self.enviados[n].get_payload()[0].get_payload(decode=True).decode()


@pytest.fixture
def smtp(db, monkeypatch):
    db.add(SystemConfig(
        smtp_server="smtp.example.com", smtp_port=587, smtp_username="u", smtp_password="clave-smtp",
        smtp_from_email="club@example.com", smtp_use_tls=True, smtp_use_ssl=False,
        frontend_url="https://piar.example.com",
    ))
    db.commit()
    servidor = ServidorFalso()
    monkeypatch.setattr(email_service.smtplib, "SMTP", servidor)
    return servidor


@pytest.fixture
def club(db):
    admin = crear_usuario(db, "admin")
    club = crear_club(db, "club", admin)
    unir(db, admin, club, "administrador")
    club.admin = admin
    return club


def invitar(client, club, email):
    return client.post(
        f"/api/clubes/{club.id}/miembros/invitar", json={"email": email}, headers=cabeceras(club.admin))


# ==================== CONTENIDO ====================

@pytest.mark.anyio
async def test_los_textos_no_pueden_meter_codigo(smtp):
    malo = '<img src=x onerror="alert(1)">'
    await EmailService.enviar_invitacion_club("a@example.com", "t", malo)
    await EmailService.enviar_bienvenida_nuevo_usuario("a@example.com", malo, malo, "t")
    await EmailService.enviar_alerta_documentacion_usuario(
        "a@example.com", malo, malo, malo, "1/1/2027", "warning", 3)
    for n in range(3):
        assert "<img" not in smtp.html(n)
        assert "&lt;img" in smtp.html(n)


@pytest.mark.anyio
async def test_el_asunto_va_en_una_linea_y_sin_escapar(smtp):
    await EmailService.enviar_invitacion_club("a@example.com", "t", "Alas & Cía\r\nBcc: otro@example.com")
    assert smtp.enviados[0]["Subject"] == "Invitación a Alas & Cía Bcc: otro@example.com - PiarAPP"
    assert smtp.enviados[0]["Bcc"] is None


# ==================== INVITACIONES ====================

def test_la_invitacion_dice_si_salio_el_correo(client, db, club, smtp):
    smtp.rechazados = {"malo@example.com"}
    r = invitar(client, club, "bueno@example.com, malo@example.com, esto-no-es-un-correo").json()
    assert (r["exitosos"], r["fallidos"]) == (2, 1)
    assert r["sin_correo"] == ["malo@example.com"]
    assert r["errores"][0]["email"] == "esto-no-es-un-correo"
    assert [m["To"] for m in smtp.enviados] == ["bueno@example.com"]
    # Aunque el correo no salga, la invitación existe
    assert db.query(Invitacion).count() == 2


def test_sin_servidor_de_correo_se_avisa(client, club):
    r = invitar(client, club, "x@example.com").json()
    assert (r["exitosos"], r["sin_correo"]) == (1, ["x@example.com"])


def test_si_el_servidor_no_responde_no_se_insiste_con_cada_correo(client, club, smtp):
    smtp.error = TimeoutError("sin respuesta")
    correos = [f"p{i}@example.com" for i in range(30)]
    r = invitar(client, club, ",".join(correos)).json()
    assert sorted(r["sin_correo"]) == sorted(correos)
    assert smtp.conexiones <= 5


def test_invitar_otra_vez_reenvia_la_misma(client, db, club, smtp):
    primera = invitar(client, club, "x@example.com").json()["invitaciones"][0]["token"]
    segunda = invitar(client, club, "X@example.com").json()["invitaciones"][0]["token"]
    assert primera == segunda
    assert db.query(Invitacion).count() == 1
    assert len(smtp.enviados) == 2
    assert primera in smtp.html()


# ==================== CORREO DE PRUEBA Y RESTABLECER ====================

@pytest.mark.parametrize("error, texto", [
    (None, None),
    (smtplib.SMTPAuthenticationError(535, b"no"), "contraseña"),
    (ConnectionRefusedError("no"), "conectar"),
    (socket.gaierror(-2, "no"), "nombre"),
    (smtplib.SMTPServerDisconnected("no"), "cortado"),
    (TimeoutError("no"), "no responde"),
])
def test_el_correo_de_prueba_dice_la_verdad(client, db, smtp, error, texto):
    jefe = crear_usuario(db, "jefe", es_superadmin=True)
    smtp.error = error
    r = client.post("/api/admin/config/test-email", json={"to_email": "x@example.com"}, headers=cabeceras(jefe))
    if error is None:
        assert r.status_code == 200
        assert len(smtp.enviados) == 1
    else:
        assert r.status_code == 400
        assert texto in r.json()["detail"]
        assert "clave-smtp" not in r.text


def test_los_espacios_al_pegar_no_se_guardan(client, db):
    jefe = crear_usuario(db, "jefe", es_superadmin=True)
    r = client.put("/api/admin/config/email", headers=cabeceras(jefe), json={
        "smtp_server": " smtp.example.com ", "smtp_port": 587, "smtp_username": "u@example.com ",
        "smtp_from_email": "u@example.com", "frontend_url": "https://piar.example.com",
    })
    assert r.status_code == 200
    config = db.query(SystemConfig).one()
    assert (config.smtp_server, config.smtp_username) == ("smtp.example.com", "u@example.com")


def test_restablecer_no_delata_que_el_correo_fallo(client, db, smtp):
    crear_usuario(db, "existe", contraseña_hash="x")
    smtp.error = TimeoutError("sin respuesta")
    url = "/api/auth/solicitar-reset-contrasena"
    existe = client.post(url, json={"email": "existe@example.com"})
    no_existe = client.post(url, json={"email": "nadie@example.com"})
    assert (existe.status_code, existe.json()) == (no_existe.status_code, no_existe.json())
    assert smtp.conexiones == 1


# ==================== REGISTRO ====================

@pytest.mark.parametrize("falla", [False, True])
def test_no_se_registran_direcciones(client, db, club, smtp, caplog, capsys, falla):
    caplog.set_level(logging.INFO)
    if falla:
        smtp.rechazados = {"privada@example.com"}
    crear_usuario(db, "privada", contraseña_hash="x")
    invitar(client, club, "privada@example.com")
    client.post("/api/auth/solicitar-reset-contrasena", json={"email": "privada@example.com"})
    assert "privada@" not in caplog.text + capsys.readouterr().out
    if falla:
        assert "SMTPRecipientsRefused" in caplog.text
