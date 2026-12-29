"""Los fallos internos van al registro; quien usa la aplicación ve un texto que no revela nada."""
import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.agent import service
from app.agent.service import AsistenteDesactivado
from app.config import Settings
from app.database import db as modulo_db
from app.main import app
from app.services import data_transfer
from app.services.scheduler_service import SchedulerService
from tests.ayudas import cabeceras, crear_usuario

SECRETO = "postgres://piar:clave@servidor-interno/piar"


def falla(*_, **__):
    raise RuntimeError(SECRETO)


@pytest.fixture
def jefe(db):
    return crear_usuario(db, "jefe", es_superadmin=True)


@pytest.mark.parametrize("metodo, ruta, objeto, funcion", [
    ("POST", "/database/backup", data_transfer, "create_backup_file"),
    ("GET", "/database/backups", data_transfer, "list_backup_files"),
    ("GET", "/scheduler/status", SchedulerService, "get_status"),
])
def test_la_administracion_no_ensena_la_excepcion(client, jefe, monkeypatch, caplog, metodo, ruta, objeto, funcion):
    monkeypatch.setattr(objeto, funcion, falla)
    r = client.request(metodo, f"/api/admin{ruta}", headers=cabeceras(jefe))
    assert r.status_code == 500
    assert SECRETO not in r.text
    assert "registro del servidor" in r.json()["detail"]
    assert SECRETO in caplog.text


def test_un_fallo_inesperado_tampoco(jefe, monkeypatch):
    monkeypatch.setattr(data_transfer, "get_backups_dir", falla)
    r = TestClient(app, raise_server_exceptions=False).get(
        "/api/admin/database/backups/x.json", headers=cabeceras(jefe))
    assert r.status_code == 500
    assert SECRETO not in r.text


def test_ninguna_ruta_devuelve_el_texto_de_una_excepcion_en_un_500():
    """Vigila el código: el patrón que se repetía por las rutas no debe volver."""
    patron = re.compile(r"(status_code=(500|status\.HTTP_500\w+)|HTTPException\(50[02])[^)]*?(str\(e\)|\{e\})", re.S)
    for fichero in Path(modulo_db.__file__).parents[1].rglob("*.py"):
        assert not patron.search(fichero.read_text(encoding="utf-8")), fichero.name


# ==================== ASISTENTE ====================

def test_quien_chatea_no_ve_el_error_del_proveedor(client, db, monkeypatch, caplog):
    usuario = crear_usuario(db, "socio")

    async def proveedor_roto(**_):
        raise RuntimeError(SECRETO)

    monkeypatch.setattr(service, "handle_turn", proveedor_roto)
    r = client.post("/api/chat/send", json={"message": "hola"}, headers=cabeceras(usuario))
    assert r.status_code == 503
    assert SECRETO not in r.text
    assert SECRETO in caplog.text

    async def apagado(**_):
        raise AsistenteDesactivado("El agente está deshabilitado por el administrador.")

    monkeypatch.setattr(service, "handle_turn", apagado)
    r = client.post("/api/chat/send", json={"message": "hola"}, headers=cabeceras(usuario))
    assert "deshabilitado" in r.json()["detail"]


def test_el_diagnostico_del_asistente_es_del_superadministrador(client, db, jefe, monkeypatch):
    async def diagnostico(**_):
        return {"debug_log": []}

    monkeypatch.setattr(service, "handle_turn_debug", diagnostico)
    usuario = crear_usuario(db, "socio")
    cuerpo = {"message": "hola"}
    assert client.post("/api/chat/debug", json=cuerpo, headers=cabeceras(usuario)).status_code == 403
    assert client.post("/api/chat/debug", json=cuerpo, headers=cabeceras(jefe)).status_code == 200


# ==================== REGISTRO Y ORÍGENES ====================

def test_los_errores_de_la_base_no_llevan_los_datos():
    assert modulo_db.engine.hide_parameters


def test_no_hay_direcciones_de_desarrollo_en_los_origenes():
    for origen in Settings.model_fields["cors_origins"].default:
        assert re.match(r"http://(localhost|127\.0\.0\.1):\d+$", origen), origen
