"""Aislamiento entre clubes, documentos personales, usuarios desactivados y migraciones."""
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import IntegrityError

import app.main as main
from app.config import settings
from app.database import migrations
from app.database.db import Base
from app.models.documentacion_reglamentaria import DocumentacionReglamentaria
from app.models.tareas_comunitarias import (
    ParticipanteTarea, PeriodoPremios, Premio, TareaComunitaria
)
from app.services.auth_service import AuthService
from app.services.google_oauth_service import GoogleOAuthService
from tests.ayudas import cabeceras, crear_club, crear_usuario, unir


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
    """Apunta las migraciones a una base nueva, del mismo motor que el resto de las pruebas."""
    principal = make_url(settings.database_url)
    en_postgres = principal.get_backend_name() == "postgresql"
    if en_postgres:
        nueva = f"{principal.database}_nueva"
        servidor = create_engine(principal, isolation_level="AUTOCOMMIT")
        with servidor.connect() as conexion:
            conexion.execute(text(f'DROP DATABASE IF EXISTS "{nueva}"'))
            conexion.execute(text(f'CREATE DATABASE "{nueva}"'))
        url = principal.set(database=nueva).render_as_string(hide_password=False)
    else:
        url = f"sqlite:///{(tmp_path / 'nueva.db').as_posix()}"
    engine = create_engine(url)
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(migrations, "engine", engine)
    yield engine
    engine.dispose()
    if en_postgres:
        with servidor.connect() as conexion:
            conexion.execute(text(f'DROP DATABASE "{nueva}"'))
        servidor.dispose()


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
    # No se parte de los modelos: ya tienen lo que añaden las migraciones posteriores
    from alembic import command
    command.upgrade(migrations.get_alembic_config(), "175a4cee737c")
    with bd_vacia.begin() as conexion:
        conexion.exec_driver_sql("UPDATE alembic_version SET version_num = '0001_initial'")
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


def test_los_roles_antiguos_se_convierten(bd_vacia):
    from alembic import command
    command.upgrade(migrations.get_alembic_config(), "175a4cee737c")
    antiguos = ["administrador", "propietario", "miembro", "socio", "tesorero"]
    with bd_vacia.begin() as conexion:
        conexion.exec_driver_sql("INSERT INTO usuarios (id, email, nombre_completo) VALUES (1, 'a@example.com', 'A')")
        conexion.exec_driver_sql("INSERT INTO clubes (id, nombre, slug, creador_id) VALUES (1, 'A', 'a', 1)")
        for i, rol in enumerate(antiguos, 1):
            fila = {"id": i, "rol": rol, "token": str(i)}
            conexion.execute(text(
                "INSERT INTO miembro_club (id, usuario_id, club_id, rol, estado) VALUES (:id, 1, 1, :rol, 'activo')"), fila)
            conexion.execute(text(
                "INSERT INTO invitaciones (id, club_id, email, rol, token, estado, creado_por_id, fecha_vencimiento)"
                " VALUES (:id, 1, 'x@example.com', :rol, :token, 'pendiente', 1, '2027-01-01 00:00:00')"), fila)
    migrations.run_migrations()
    with bd_vacia.connect() as conexion:
        for tabla in ("miembro_club", "invitaciones"):
            roles = [f[0] for f in conexion.exec_driver_sql(f"SELECT rol FROM {tabla} ORDER BY id")]
            assert roles == ["administrador", "administrador", "socio", "socio", "socio"]


def test_el_origen_de_las_camaras_se_convierte_y_se_puede_deshacer(bd_vacia):
    """ORI-15."""
    from alembic import command
    casos = [((True, False, None), "ftp"), ((True, False, "x"), "ftp"), ((True, True, "x"), "http"),
             ((False, True, "x"), "desactivada"), ((False, False, None), "desactivada")]
    config = migrations.get_alembic_config()
    command.upgrade(config, "7e4b2c9a6d13")
    with bd_vacia.begin() as conexion:
        conexion.exec_driver_sql("INSERT INTO usuarios (id, email, nombre_completo) VALUES (1, 'a@example.com', 'A')")
        conexion.exec_driver_sql("INSERT INTO clubes (id, nombre, slug, creador_id) VALUES (1, 'A', 'a', 1)")
        conexion.exec_driver_sql("INSERT INTO camaras (id, club_id, numero, nombre, activa) VALUES (1, 1, 1, 'Pista', true)")
    for (activa, recogida, url), origen in casos:
        with bd_vacia.begin() as conexion:
            conexion.execute(text("UPDATE camaras SET activa = :a, recogida_activa = :r, url_recogida = :u"),
                             {"a": activa, "r": recogida, "u": url})
        command.upgrade(config, "a4d86f1b3e57")
        with bd_vacia.connect() as conexion:
            assert conexion.execute(text("SELECT origen, url_recogida, nombre FROM camaras")).one() == (origen, url, "Pista")
        command.downgrade(config, "7e4b2c9a6d13")
        with bd_vacia.connect() as conexion:
            fila = conexion.execute(text("SELECT activa, recogida_activa, url_recogida FROM camaras")).one()
        # Desactivada, no se recuerda si la recogida estaba activa: entonces tampoco funcionaba
        assert (bool(fila[0]), bool(fila[1]), fila[2]) == (activa, recogida and activa, url)


def test_la_tecnologia_de_quien_ya_estaba_en_un_canal_queda_sin_conocer(bd_vacia):
    """CNL-28: no se supone. Se puede deshacer sin perder las reservas."""
    from alembic import command
    config = migrations.get_alembic_config()
    command.upgrade(config, "a4d86f1b3e57")
    with bd_vacia.begin() as conexion:
        conexion.exec_driver_sql("INSERT INTO usuarios (id, email, nombre_completo) VALUES (1, 'a@example.com', 'A')")
        conexion.exec_driver_sql("INSERT INTO clubes (id, nombre, slug, creador_id) VALUES (1, 'A', 'a', 1)")
        conexion.exec_driver_sql("INSERT INTO canal_ocupaciones (id, club_id, canal_numero, usuario_id, en_vuelo) VALUES (1, 1, 4, 1, true)")
        conexion.exec_driver_sql("INSERT INTO invitado_sesiones (token, club_id, nombre, canal_numero, en_vuelo) VALUES ('t', 1, 'Eva', 5, false)")
    command.upgrade(config, "c3f7a90e52d8")
    for tabla, canal in (("canal_ocupaciones", 4), ("invitado_sesiones", 5)):
        with bd_vacia.connect() as conexion:
            assert conexion.execute(text(f"SELECT canal_numero, tecnologia FROM {tabla}")).one() == (canal, None)
        with pytest.raises(IntegrityError), bd_vacia.begin() as conexion:
            conexion.exec_driver_sql(f"UPDATE {tabla} SET tecnologia = 'otra'")
        with bd_vacia.begin() as conexion:
            conexion.exec_driver_sql(f"UPDATE {tabla} SET tecnologia = 'digital'")
    command.downgrade(config, "a4d86f1b3e57")
    for tabla, canal in (("canal_ocupaciones", 4), ("invitado_sesiones", 5)):
        assert "tecnologia" not in {c["name"] for c in inspect(bd_vacia).get_columns(tabla)}
        with bd_vacia.connect() as conexion:
            assert conexion.execute(text(f"SELECT canal_numero FROM {tabla}")).scalar_one() == canal


def test_las_migraciones_no_apagan_el_registro(bd_vacia):
    import logging
    nivel = logging.getLogger().level
    migrations.run_migrations()
    assert not logging.getLogger("app.services.email_service").disabled
    assert logging.getLogger().level == nivel


def test_la_aplicacion_no_arranca_si_fallan_las_migraciones(monkeypatch):
    def falla():
        raise RuntimeError("migración rota")

    monkeypatch.setattr(migrations, "run_migrations", falla)
    with pytest.raises(RuntimeError, match="migración rota"):
        with TestClient(main.app):
            pass
