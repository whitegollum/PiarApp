"""La API no arranca en producción con una clave de sesión que cualquiera conoce.

Requisitos: docs/especificaciones/arranque-seguro-requisitos.md
"""
import logging
import secrets

import pytest
from fastapi.testclient import TestClient

from app import main
from app.config import Settings, settings
from app.database import migrations
from app.services.scheduler_service import SchedulerService
from app.utils.security import AuthUtils, CLAVES_PUBLICADAS

POSTGRES = "postgresql+psycopg2://piar:piar@postgres:5432/piar"
SQLITE = "sqlite:///./data/piar.db"
PROPIA = secrets.token_urlsafe(32)
CORTA = "k" * 31


@pytest.fixture
def pasos(monkeypatch):
    """Qué se ha llegado a ejecutar, sin tocar la base ni programar tareas."""
    hechos = []
    monkeypatch.setattr(migrations, "run_migrations", lambda: hechos.append("migraciones"))
    monkeypatch.setattr(SchedulerService, "start", lambda: hechos.append("tareas"))
    monkeypatch.setattr(SchedulerService, "shutdown", lambda: None)
    return hechos


def configurar(monkeypatch, url, clave):
    monkeypatch.setattr(settings, "database_url", url)
    monkeypatch.setattr(settings, "secret_key", clave)


def arrancar():
    with TestClient(main.app) as cliente:
        assert cliente.get("/api/health").status_code == 200


@pytest.mark.parametrize("clave", ["", "   ", CORTA, f"  {CORTA}  ", *sorted(CLAVES_PUBLICADAS)])
def test_en_produccion_no_arranca_con_una_clave_insegura(monkeypatch, pasos, caplog, clave):
    """ARR-1 a ARR-5: se detiene antes de las migraciones, y lo explica sin enseñar la clave."""
    configurar(monkeypatch, POSTGRES, clave)
    with pytest.raises(RuntimeError) as error:
        arrancar()

    assert pasos == []
    texto = str(error.value) + caplog.text
    assert "SECRET_KEY" in texto and "secrets.token_urlsafe" in texto
    if clave.strip():
        assert clave.strip() not in texto


def test_en_produccion_arranca_con_una_clave_propia(monkeypatch, pasos, caplog):
    configurar(monkeypatch, POSTGRES, PROPIA)
    arrancar()
    assert pasos == ["migraciones", "tareas"]
    assert settings.secret_key == PROPIA
    assert "SECRET_KEY" not in caplog.text


@pytest.mark.parametrize("clave", [CORTA, *sorted(CLAVES_PUBLICADAS)])
def test_en_desarrollo_arranca_y_avisa(monkeypatch, pasos, caplog, clave):
    """ARR-6"""
    caplog.set_level(logging.WARNING)
    configurar(monkeypatch, SQLITE, clave)
    arrancar()
    assert pasos == ["migraciones", "tareas"]
    assert settings.secret_key == clave
    assert "SECRET_KEY" in caplog.text
    assert clave not in caplog.text


@pytest.mark.parametrize("clave", ["", "   "])
def test_en_desarrollo_sin_clave_se_usa_una_al_azar(monkeypatch, pasos, caplog, clave):
    """ARR-6: nunca se firma con la clave vacía."""
    caplog.set_level(logging.WARNING)
    usadas = set()
    for _ in range(2):
        configurar(monkeypatch, SQLITE, clave)
        arrancar()
        usadas.add(settings.secret_key)
        assert AuthUtils.decode_token(AuthUtils.create_access_token({"sub": "1"}))["sub"] == "1"
    assert len(usadas) == 2 and all(len(k) >= 32 for k in usadas)
    assert "se cerrarán al reiniciar" in caplog.text
    assert not any(k in caplog.text for k in usadas)


def test_no_hay_clave_por_defecto():
    """ARR-1: si falta la variable, la clave queda vacía, y no una que esté en el código."""
    assert Settings.model_fields["secret_key"].default == ""
