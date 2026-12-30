"""Borrar algo que tiene otros datos colgando. PostgreSQL lo impide si no se borran antes; SQLite calla."""
from datetime import datetime

import pytest

from app.agent.models import ChatMessage, ChatSession
from app.database.db import Base
from app.models.asistencia import AsistenciaEvento
from app.models.camara import Camara
from app.models.canal import CanalOcupacion
from app.models.comentario import Comentario
from app.models.evento import Evento
from app.models.invitado import InvitadoSesion
from app.models.noticia import Noticia
from app.models.tareas_comunitarias import (
    ParticipanteTarea, PeriodoPremios, Premio, PuntuacionUsuario, TareaComunitaria
)
from tests.ayudas import cabeceras, crear_club, crear_usuario, invitar, unir


@pytest.fixture
def club_lleno(db):
    admin = crear_usuario(db, "admin", es_superadmin=True)
    club = crear_club(db, "lleno", admin)
    unir(db, admin, club, "administrador")
    invitar(db, club, "x@example.com", admin)
    ahora = datetime(2026, 1, 1)
    noticia = Noticia(club_id=club.id, titulo="N", contenido="C", autor_id=admin.id)
    evento = Evento(club_id=club.id, nombre="E", tipo="volar", fecha_inicio=ahora)
    tarea = TareaComunitaria(club_id=club.id, titulo="T", puntos=5, creador_id=admin.id)
    periodo = PeriodoPremios(club_id=club.id, nombre="P", fecha_inicio=ahora, fecha_fin=ahora)
    charla = ChatSession(user_id=admin.id, club_id=club.id)
    db.add_all([noticia, evento, tarea, periodo, charla])
    db.commit()
    db.add_all([
        Comentario(noticia_id=noticia.id, autor_id=admin.id, contenido="Hola"),
        AsistenciaEvento(evento_id=evento.id, usuario_id=admin.id, estado="inscrito"),
        ParticipanteTarea(tarea_id=tarea.id, usuario_id=admin.id),
        PuntuacionUsuario(club_id=club.id, usuario_id=admin.id, tarea_id=tarea.id, puntos=5),
        Premio(periodo_id=periodo.id, club_id=club.id, nombre="Trofeo", posicion=1),
        ChatMessage(session_id=charla.id, role="user", content="Hola"),
        CanalOcupacion(usuario_id=admin.id, club_id=club.id, canal_numero=1),
        InvitadoSesion(club_id=club.id, nombre="I", token="t"),
        Camara(club_id=club.id, numero=1, nombre="Pista"),
    ])
    db.commit()
    return admin, club, noticia, evento, tarea


def test_borrar_un_evento_con_inscritos(client, db, club_lleno):
    admin, club, _, evento, _ = club_lleno
    r = client.delete(f"/api/clubes/{club.id}/eventos/{evento.id}", headers=cabeceras(admin))
    assert r.status_code == 200
    assert db.query(Evento).count() == db.query(AsistenciaEvento).count() == 0


def test_borrar_una_noticia_con_comentarios(client, db, club_lleno):
    admin, club, noticia, _, _ = club_lleno
    r = client.delete(f"/api/clubes/{club.id}/noticias/{noticia.id}", headers=cabeceras(admin))
    assert r.status_code == 200
    assert db.query(Noticia).count() == db.query(Comentario).count() == 0


def test_borrar_una_tarea_quita_los_puntos_que_dio(client, db, club_lleno):
    admin, club, _, _, tarea = club_lleno
    otra = TareaComunitaria(club_id=club.id, titulo="Otra", puntos=3, creador_id=admin.id)
    db.add(otra)
    db.commit()
    db.add(PuntuacionUsuario(club_id=club.id, usuario_id=admin.id, tarea_id=otra.id, puntos=3))
    db.commit()
    r = client.delete(f"/api/clubes/{club.id}/tareas-comunitarias/{tarea.id}", headers=cabeceras(admin))
    assert r.status_code == 200
    db.expire_all()
    assert [p.puntos for p in db.query(PuntuacionUsuario)] == [3]
    assert db.query(ParticipanteTarea).count() == 0


def test_borrar_un_club_con_todo_lo_suyo(client, db, club_lleno):
    admin, club, *_ = club_lleno
    r = client.post(f"/api/admin/clubes/{club.id}/delete", headers=cabeceras(admin))
    assert r.status_code == 200, r.text
    db.expire_all()
    # Solo quedan las personas y sus conversaciones con el asistente, ya sin club
    con_datos = {t.name for t in Base.metadata.sorted_tables if db.execute(t.select()).first()}
    assert con_datos == {"usuarios", "chat_sessions", "chat_messages"}
    assert db.query(ChatSession).one().club_id is None
