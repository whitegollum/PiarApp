"""Aislamiento entre clubes, documentos personales, usuarios desactivados y migraciones."""
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect

import app.main as main
from app.config import settings
from app.database import migrations
from app.database.db import Base
from app.models.club import Club
from app.models.documentacion_reglamentaria import DocumentacionReglamentaria
from app.models.miembro_club import MiembroClub
from app.models.tareas_comunitarias import (
    ParticipanteTarea, PeriodoPremios, Premio, TareaComunitaria
)
from app.models.usuario import Usuario
from app.services.auth_service import AuthService
from app.services.google_oauth_service import GoogleOAuthService


def crear_usuario(db, nombre, **extra):
    usuario = Usuario(email=f"{nombre}@example.com", nombre_completo=nombre, activo=True, **extra)
    db.add(usuario)
    db.commit()
    return usuario


def crear_club(db, slug, creador):
    club = Club(nombre=slug, slug=slug, creador_id=creador.id)
    db.add(club)
    db.commit()
    return club


def unir(db, usuario, club, rol="socio", estado="activo"):
    db.add(MiembroClub(usuario_id=usuario.id, club_id=club.id, rol=rol, estado=estado))
    db.commit()


def cabeceras(usuario):
    return {"Authorization": f"Bearer {AuthService.crear_tokens(usuario).access_token}"}


# ==================== AISLAMIENTO ENTRE CLUBES ====================

@pytest.fixture
def dos_clubes(db):
    """El administrador de A intenta actuar, desde la URL de A, sobre datos de B."""
    admin_a = crear_usuario(db, "admin-a")
    admin_b = crear_usuario(db, "admin-b")
    club_a, club_b = crear_club(db, "a", admin_a), crear_club(db, "b", admin_b)
    unir(db, admin_a, club_a, "administrador")
    unir(db, admin_b, club_b, "administrador")

    tarea = TareaComunitaria(club_id=club_b.id, titulo="Tarea de B", puntos=5, creador_id=admin_b.id)
    periodo = PeriodoPremios(
        club_id=club_b.id, nombre="Periodo de B", tipo="mensual", estado="activo",
        fecha_inicio=datetime(2026, 1, 1), fecha_fin=datetime(2026, 1, 31),
    )
    db.add_all([tarea, periodo])
    db.commit()
    return admin_a, admin_b, club_a, club_b, tarea, periodo


@pytest.mark.parametrize("metodo, accion, datos", [
    ("PUT", "", {"titulo": "Cambiada"}),
    ("DELETE", "", None),
    ("POST", "/inscribirse", None),
    ("POST", "/aprobar", None),
    ("POST", "/rechazar", {"motivo": "Desde otro club"}),
])
def test_tarea_de_otro_club_no_existe(client, db, dos_clubes, metodo, accion, datos):
    admin_a, _, club_a, _, tarea, _ = dos_clubes
    r = client.request(
        metodo, f"/api/clubes/{club_a.id}/tareas-comunitarias/{tarea.id}{accion}",
        json=datos, headers=cabeceras(admin_a),
    )
    assert r.status_code == 404
    db.expire_all()
    intacta = db.query(TareaComunitaria).one()
    assert (intacta.titulo, intacta.estado) == ("Tarea de B", "abierta")
    assert db.query(ParticipanteTarea).count() == 0


def test_no_se_borra_una_inscripcion_desde_otro_club(client, db, dos_clubes):
    admin_a, _, club_a, _, tarea, _ = dos_clubes
    db.add(ParticipanteTarea(tarea_id=tarea.id, usuario_id=admin_a.id))
    db.commit()
    r = client.delete(
        f"/api/clubes/{club_a.id}/tareas-comunitarias/{tarea.id}/inscribirse",
        headers=cabeceras(admin_a),
    )
    assert r.status_code == 404
    assert db.query(ParticipanteTarea).count() == 1


@pytest.mark.parametrize("metodo, ruta, datos", [
    ("POST", "periodos-premios/{id}/cerrar", None),
    ("POST", "periodos-premios/{id}/confirmar", None),
    ("POST", "periodos-premios/{id}/premios", {"nombre": "Trofeo", "posicion": 1}),
    ("GET", "ranking/periodo/{id}", None),
])
def test_periodo_de_otro_club_no_existe(client, db, dos_clubes, metodo, ruta, datos):
    admin_a, _, club_a, _, _, periodo = dos_clubes
    r = client.request(
        metodo, f"/api/clubes/{club_a.id}/{ruta.format(id=periodo.id)}",
        json=datos, headers=cabeceras(admin_a),
    )
    assert r.status_code == 404
    db.expire_all()
    assert db.query(PeriodoPremios).one().estado == "activo"
    assert db.query(Premio).count() == 0


def test_el_administrador_del_club_sigue_gestionando_lo_suyo(client, dos_clubes):
    _, admin_b, _, club_b, tarea, periodo = dos_clubes
    base, h = f"/api/clubes/{club_b.id}", cabeceras(admin_b)
    url = f"{base}/tareas-comunitarias/{tarea.id}"

    assert client.put(url, json={"titulo": "Nueva"}, headers=h).json()["titulo"] == "Nueva"
    assert client.post(f"{url}/inscribirse", headers=h).status_code == 200
    assert client.delete(f"{url}/inscribirse", headers=h).status_code == 200
    assert client.post(f"{url}/inscribirse", headers=h).status_code == 200
    assert client.post(f"{url}/aprobar", headers=h).json()["participantes_premiados"] == 1
    assert client.post(f"{url}/rechazar", json={"motivo": "No se hizo"}, headers=h).status_code == 200
    assert client.delete(url, headers=h).status_code == 200

    url = f"{base}/periodos-premios/{periodo.id}"
    assert client.post(f"{url}/premios", json={"nombre": "Trofeo", "posicion": 1}, headers=h).status_code == 200
    assert client.get(f"{base}/ranking/periodo/{periodo.id}", headers=h).status_code == 200
    assert client.post(f"{url}/cerrar", headers=h).status_code == 200
    assert client.post(f"{url}/confirmar", headers=h).status_code == 200


# ==================== DOCUMENTOS PERSONALES ====================

def test_quien_puede_ver_los_documentos_de_un_socio(client, db):
    titular = crear_usuario(db, "titular")
    admin = crear_usuario(db, "admin")
    club, otro_club = crear_club(db, "suyo", admin), crear_club(db, "ajeno", admin)
    unir(db, titular, club)
    unir(db, admin, club, "administrador")

    companero = crear_usuario(db, "companero")
    unir(db, companero, club)
    admin_ajeno = crear_usuario(db, "admin-ajeno")
    unir(db, admin_ajeno, otro_club, "administrador")
    admin_suspendido = crear_usuario(db, "admin-suspendido")
    unir(db, admin_suspendido, club, "administrador", estado="suspendido")
    superadmin = crear_usuario(db, "super", es_superadmin=True)

    db.add(DocumentacionReglamentaria(
        usuario_id=titular.id, rc_archivo=b"rc", carnet_archivo=b"carnet"
    ))
    db.commit()

    base = f"/api/documentacion/usuarios/{titular.id}"
    for ruta in (base, f"{base}/rc", f"{base}/carnet"):
        for usuario in (titular, admin, superadmin):
            assert client.get(ruta, headers=cabeceras(usuario)).status_code == 200, usuario.email
        for usuario in (companero, admin_ajeno, admin_suspendido):
            assert client.get(ruta, headers=cabeceras(usuario)).status_code == 403, usuario.email


# ==================== USUARIOS DESACTIVADOS ====================

def test_desactivar_un_usuario_corta_su_sesion(client, db):
    usuario = crear_usuario(db, "baja")
    tokens = AuthService.crear_tokens(usuario)
    h = {"Authorization": f"Bearer {tokens.access_token}"}
    refresco = {"refresh_token": tokens.refresh_token}
    assert client.get("/api/auth/usuarios/me", headers=h).status_code == 200
    assert client.post("/api/auth/refresh-token", json=refresco).status_code == 200

    usuario.activo = False
    db.commit()
    assert client.get("/api/auth/usuarios/me", headers=h).status_code == 401
    assert client.post("/api/auth/refresh-token", json=refresco).status_code == 401


def test_un_usuario_desactivado_no_entra_con_google(client, db, monkeypatch):
    usuario = crear_usuario(db, "google", google_id="g-1")
    usuario.activo = False
    db.commit()

    async def perfil(_token):
        return {"id": "g-1", "email": usuario.email, "name": "Google"}

    monkeypatch.setattr(GoogleOAuthService, "validar_google_token", staticmethod(perfil))
    r = client.post("/api/auth/google-login", json={"google_token": "x"})
    assert r.status_code == 403
    assert "tokens" not in r.json()


# ==================== MIGRACIONES ====================

@pytest.fixture
def bd_vacia(tmp_path, monkeypatch):
    """Apunta las migraciones a un fichero nuevo."""
    url = f"sqlite:///{(tmp_path / 'nueva.db').as_posix()}"
    engine = create_engine(url)
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(migrations, "engine", engine)
    yield engine
    engine.dispose()


def diferencias_con_los_modelos(engine):
    from alembic.autogenerate import compare_metadata
    from alembic.runtime.migration import MigrationContext
    with engine.connect() as conexion:
        contexto = MigrationContext.configure(conexion, opts={"compare_type": True})
        return compare_metadata(contexto, Base.metadata)


def test_instalacion_desde_cero(bd_vacia):
    migrations.run_migrations()
    assert migrations.get_migration_state()["up_to_date"]
    assert diferencias_con_los_modelos(bd_vacia) == []


def test_recupera_una_instalacion_que_se_quedo_a_medias(bd_vacia):
    """La migración inicial antigua ya creaba sub_canal y la siguiente fallaba."""
    Base.metadata.create_all(bd_vacia)
    with bd_vacia.begin() as conexion:
        conexion.exec_driver_sql("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conexion.exec_driver_sql("INSERT INTO alembic_version VALUES ('0001_initial')")
    migrations.run_migrations()
    assert migrations.get_migration_state()["up_to_date"]
    assert diferencias_con_los_modelos(bd_vacia) == []


def test_la_segunda_migracion_anade_las_columnas(bd_vacia):
    from alembic import command
    command.upgrade(migrations.get_alembic_config(), "0001_initial")
    for tabla in ("canal_ocupaciones", "invitado_sesiones"):
        assert "sub_canal" not in {c["name"] for c in inspect(bd_vacia).get_columns(tabla)}
    migrations.run_migrations()
    for tabla in ("canal_ocupaciones", "invitado_sesiones"):
        assert "sub_canal" in {c["name"] for c in inspect(bd_vacia).get_columns(tabla)}


def test_la_aplicacion_no_arranca_si_fallan_las_migraciones(monkeypatch):
    def falla():
        raise RuntimeError("migración rota")

    monkeypatch.setattr(migrations, "run_migrations", falla)
    with pytest.raises(RuntimeError, match="migración rota"):
        with TestClient(main.app):
            pass
