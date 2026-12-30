"""Quién entra en cada ruta de club. Recorre las rutas registradas: una nueva queda cubierta sola."""
import re
from datetime import datetime

import pytest

from app.main import app
from app.models.alerta import Alerta
from app.models.comentario import Comentario
from app.models.evento import Evento
from app.models.instalacion import ContrasenaInstalacion
from app.models.invitacion import Invitacion
from app.models.miembro_club import MiembroClub
from app.models.noticia import Noticia
from tests.ayudas import cabeceras, crear_club, crear_usuario, invitar, unir

RUTAS_DE_CLUB = sorted(
    (metodo, ruta.path)
    for ruta in app.routes
    # Los invitados entran con el token de su sesión, no con una cuenta
    if "{club_id}" in ruta.path and "/invitados/" not in ruta.path
    for metodo in ruta.methods - {"HEAD", "OPTIONS"}
)

# Lo que puede hacer cualquier socio activo. Todo lo demás exige administrar el club.
DE_SOCIO = {
    ("GET", "/api/clubes/{club_id}"),
    ("GET", "/api/clubes/mi-rol/{club_id}"),
    ("GET", "/api/clubes/{club_id}/miembros"),
    ("GET", "/api/clubes/{club_id}/contenido-reciente"),
    ("GET", "/api/clubes/{club_id}/noticias"),
    ("GET", "/api/clubes/{club_id}/noticias/{noticia_id}"),
    ("GET", "/api/clubes/{club_id}/noticias/{noticia_id}/comentarios"),
    ("POST", "/api/clubes/{club_id}/noticias/{noticia_id}/comentarios"),
    # Estas tres son de quien lo escribió o de un administrador: se prueban aparte
    ("PUT", "/api/clubes/{club_id}/noticias/{noticia_id}"),
    ("DELETE", "/api/clubes/{club_id}/noticias/{noticia_id}"),
    ("DELETE", "/api/clubes/{club_id}/noticias/{noticia_id}/comentarios/{comentario_id}"),
    ("GET", "/api/clubes/{club_id}/eventos"),
    ("GET", "/api/clubes/{club_id}/eventos/{evento_id}"),
    ("GET", "/api/clubes/{club_id}/eventos/{evento_id}/asistencia"),
    ("POST", "/api/clubes/{club_id}/eventos/{evento_id}/asistencia"),
    ("GET", "/api/clubes/{club_id}/eventos/{evento_id}/mi-asistencia"),
    ("GET", "/api/clubes/{club_id}/productos"),
    ("GET", "/api/clubes/{club_id}/productos/{producto_id}"),
    ("POST", "/api/clubes/{club_id}/productos/{producto_id}/click"),
    ("GET", "/api/clubes/{club_id}/instalacion/password"),
    ("GET", "/api/clubes/{club_id}/canales"),
    ("GET", "/api/clubes/{club_id}/camaras/ultimas"),
    ("GET", "/api/clubes/{club_id}/camaras/{numero}/imagen"),
    ("POST", "/api/clubes/{club_id}/canales/{canal_numero}/ocupar"),
    ("POST", "/api/clubes/{club_id}/canales/{canal_numero}/liberar"),
    ("POST", "/api/clubes/{club_id}/canales/{canal_numero}/vuelo"),
    ("POST", "/api/clubes/{club_id}/canales/tecnologia"),
    ("GET", "/api/clubes/{club_id}/qr-invitado"),
    ("GET", "/api/clubes/{club_id}/tareas-comunitarias"),
    ("GET", "/api/clubes/{club_id}/tareas-comunitarias/{tarea_id}"),
    ("POST", "/api/clubes/{club_id}/tareas-comunitarias/{tarea_id}/inscribirse"),
    ("DELETE", "/api/clubes/{club_id}/tareas-comunitarias/{tarea_id}/inscribirse"),
    ("GET", "/api/clubes/{club_id}/ranking"),
    ("GET", "/api/clubes/{club_id}/ranking/periodo/{periodo_id}"),
    ("GET", "/api/clubes/{club_id}/periodos-premios"),
    ("GET", "/api/clubes/{club_id}/periodos-premios/{periodo_id}"),
}


@pytest.fixture
def club(db):
    dueno = crear_usuario(db, "dueno")
    club = crear_club(db, "club", dueno)
    unir(db, dueno, club, "administrador")
    db.add(ContrasenaInstalacion(club_id=club.id, codigo="SECRETO", creado_por_id=dueno.id, activa=True))
    db.commit()
    return club


def pedir(client, metodo, ruta, club, usuario):
    """Pide la ruta sin cuerpo: el permiso se comprueba antes de mirar los datos."""
    url = re.sub(r"\{\w+\}", "1", ruta.replace("{club_id}", str(club.id)))
    return client.request(metodo, url, headers=cabeceras(usuario) if usuario else {})


def test_la_lista_de_rutas_de_socio_esta_al_dia():
    assert DE_SOCIO <= set(RUTAS_DE_CLUB)


@pytest.mark.parametrize("metodo, ruta", RUTAS_DE_CLUB)
def test_quien_no_esta_activo_en_el_club_no_entra(client, db, club, metodo, ruta):
    otro = crear_club(db, "otro", crear_usuario(db, "creador"))
    ajeno = crear_usuario(db, "ajeno")
    unir(db, ajeno, otro, "administrador")
    socio_baja = crear_usuario(db, "socio-baja")
    unir(db, socio_baja, club, "socio", "inactivo")
    admin_baja = crear_usuario(db, "admin-baja")
    unir(db, admin_baja, club, "administrador", "inactivo")

    assert pedir(client, metodo, ruta, club, None).status_code == 401
    for usuario in (ajeno, socio_baja, admin_baja):
        r = pedir(client, metodo, ruta, club, usuario)
        assert r.status_code == 403, f"{usuario.email}: {r.status_code} {r.text}"


@pytest.mark.parametrize("metodo, ruta", [r for r in RUTAS_DE_CLUB if r not in DE_SOCIO])
def test_un_socio_no_administra(client, db, club, metodo, ruta):
    socio = crear_usuario(db, "socio")
    unir(db, socio, club)
    assert pedir(client, metodo, ruta, club, socio).status_code == 403


@pytest.mark.parametrize("metodo, ruta", sorted(DE_SOCIO))
def test_un_socio_usa_lo_suyo(client, db, club, metodo, ruta):
    socio = crear_usuario(db, "socio")
    unir(db, socio, club)
    assert pedir(client, metodo, ruta, club, socio).status_code not in (401, 403)


def test_un_superadministrador_cuenta_como_administrador(client, db, club):
    jefe = crear_usuario(db, "jefe", es_superadmin=True)
    base, h = f"/api/clubes/{club.id}", cabeceras(jefe)
    assert client.get(f"/api/clubes/mi-rol/{club.id}", headers=h).json() == {"rol": "administrador"}
    assert client.get(f"{base}/instalacion/history", headers=h).status_code == 200
    assert client.get(f"{base}/miembros/invitaciones", headers=h).status_code == 200
    assert client.get("/api/clubes/9999/eventos", headers=h).status_code == 404


def test_las_rutas_de_administracion_son_del_superadministrador(client, db, club):
    admin = db.query(MiembroClub).filter(MiembroClub.club_id == club.id).one().usuario
    rutas = [
        (metodo, ruta.path)
        for ruta in app.routes
        # Aquí vuelve el navegador desde OpenAI, sin sesión: lo protege el parámetro state
        if ruta.path.startswith("/api/admin") and not ruta.path.endswith("/oauth/openai/callback")
        for metodo in ruta.methods - {"HEAD", "OPTIONS"}
    ]
    assert rutas
    for metodo, ruta in rutas:
        assert pedir(client, metodo, ruta, club, None).status_code == 401, ruta
        assert pedir(client, metodo, ruta, club, admin).status_code == 403, ruta


# ==================== AUTORES Y OTROS CLUBES ====================

def test_noticias_y_comentarios_son_de_su_autor_o_de_un_administrador(client, db, club):
    autor, companero = crear_usuario(db, "autor"), crear_usuario(db, "companero")
    unir(db, autor, club)
    unir(db, companero, club)
    noticia = Noticia(club_id=club.id, titulo="Hola", contenido="Texto", autor_id=autor.id, estado="publicada")
    db.add(noticia)
    db.commit()
    comentario = Comentario(noticia_id=noticia.id, autor_id=autor.id, contenido="Mío")
    db.add(comentario)
    db.commit()
    url = f"/api/clubes/{club.id}/noticias/{noticia.id}"
    suyo = f"{url}/comentarios/{comentario.id}"

    assert client.put(url, json={"titulo": "No"}, headers=cabeceras(companero)).status_code == 403
    assert client.delete(url, headers=cabeceras(companero)).status_code == 403
    assert client.delete(suyo, headers=cabeceras(companero)).status_code == 403
    assert client.put(url, json={"titulo": "Nuevo título"}, headers=cabeceras(autor)).status_code == 200
    assert client.delete(suyo, headers=cabeceras(autor)).status_code == 200

    # Quien fue dado de baja ya no toca ni lo que escribió
    db.query(MiembroClub).filter(MiembroClub.usuario_id == autor.id).one().estado = "inactivo"
    db.commit()
    assert client.put(url, json={"titulo": "Desde fuera"}, headers=cabeceras(autor)).status_code == 403


def test_asistentes_y_comentarios_de_otro_club_no_existen(client, db, club):
    admin = db.query(MiembroClub).filter(MiembroClub.club_id == club.id).one().usuario
    vecino = crear_usuario(db, "vecino")
    otro = crear_club(db, "otro", vecino)
    evento = Evento(club_id=otro.id, nombre="Ajeno", fecha_inicio=datetime(2026, 5, 1))
    noticia = Noticia(club_id=otro.id, titulo="Ajena", contenido="Texto", autor_id=vecino.id, estado="publicada")
    db.add_all([evento, noticia])
    db.commit()
    comentario = Comentario(noticia_id=noticia.id, autor_id=vecino.id, contenido="Ajeno")
    db.add(comentario)
    db.commit()

    base, h = f"/api/clubes/{club.id}", cabeceras(admin)
    assert client.get(f"{base}/eventos/{evento.id}/asistencia", headers=h).status_code == 404
    assert client.get(f"{base}/eventos/{evento.id}/mi-asistencia", headers=h).status_code == 404
    r = client.delete(f"{base}/noticias/{noticia.id}/comentarios/{comentario.id}", headers=h)
    assert r.status_code == 404
    assert db.query(Comentario).count() == 1


def test_un_administrador_dado_de_baja_no_resuelve_alertas(client, db, club):
    admin_baja = crear_usuario(db, "admin-baja")
    unir(db, admin_baja, club, "administrador", "inactivo")
    alerta = Alerta(
        club_id=club.id, usuario_id=admin_baja.id, tipo="documento_vencido", subtipo="seguro_rc",
        severidad="danger", titulo="RC", estado="activa",
    )
    db.add(alerta)
    db.commit()
    r = client.patch(f"/api/alertas/{alerta.id}/resolver", json={"accion": "resolver"}, headers=cabeceras(admin_baja))
    assert r.status_code == 403


def test_la_portada_no_ensena_clubes_en_los_que_ya_no_se_esta(client, db, club):
    socio = crear_usuario(db, "socio")
    unir(db, socio, club)
    db.add(Evento(club_id=club.id, nombre="Volada", fecha_inicio=datetime(2026, 5, 1)))
    db.commit()
    r = client.get("/api/dashboard/contenido-reciente", headers=cabeceras(socio))
    assert [c["titulo"] for c in r.json()] == ["Volada"]

    db.query(MiembroClub).filter(MiembroClub.usuario_id == socio.id).one().estado = "inactivo"
    db.commit()
    assert client.get("/api/dashboard/contenido-reciente", headers=cabeceras(socio)).json() == []


# ==================== ROLES Y BAJAS ====================

def test_solo_hay_dos_roles(client, db, club):
    admin = db.query(MiembroClub).filter(MiembroClub.club_id == club.id).one().usuario
    socio = crear_usuario(db, "socio")
    unir(db, socio, club)
    h = cabeceras(admin)
    url = f"/api/clubes/{club.id}/miembros/{socio.id}/rol"
    for rol in ("propietario", "admin", "miembro", "tesorero"):
        assert client.put(url, json={"rol": rol}, headers=h).status_code == 422
    r = client.post(f"/api/clubes/{club.id}/miembros/invitar", json={"email": "x@example.com", "rol": "miembro"}, headers=h)
    assert r.status_code == 422
    r = client.post(f"/api/clubes/{club.id}/miembros/invitar", json={"email": "x@example.com"}, headers=h)
    assert r.status_code == 200
    assert db.query(Invitacion).one().rol == "socio"
    for rol in ("administrador", "socio"):
        assert client.put(url, json={"rol": rol}, headers=h).json()["rol"] == rol


@pytest.mark.parametrize("baja", ["desactivar", "expulsar"])
def test_la_baja_anula_las_invitaciones_pendientes(client, db, club, baja):
    admin = db.query(MiembroClub).filter(MiembroClub.club_id == club.id).one().usuario
    socio = crear_usuario(db, "socio")
    unir(db, socio, club)
    antigua = invitar(db, club, socio.email, admin)
    ajena = invitar(db, club, "otra@example.com", admin)

    url = f"/api/clubes/{club.id}/miembros/{socio.id}"
    if baja == "desactivar":
        r = client.put(f"{url}/estado", json={"estado": "inactivo"}, headers=cabeceras(admin))
    else:
        r = client.delete(url, headers=cabeceras(admin))
    assert r.status_code == 200

    r = client.post(f"/api/auth/invitaciones/aceptar/{antigua.token}", headers=cabeceras(socio))
    assert r.status_code == 400
    assert client.get(f"/api/clubes/{club.id}", headers=cabeceras(socio)).status_code == 403
    db.expire_all()
    assert ajena.estado == "pendiente"


def test_nadie_se_da_de_baja_a_si_mismo_por_error(client, db, club):
    admin = db.query(MiembroClub).filter(MiembroClub.club_id == club.id).one().usuario
    url = f"/api/clubes/{club.id}/miembros/{admin.id}/estado"
    assert client.put(url, json={"estado": "inactivo"}, headers=cabeceras(admin)).status_code == 400
