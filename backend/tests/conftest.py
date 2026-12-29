"""Preparación común: cada prueba empieza con una base de datos temporal y vacía."""
import os
import shutil
import tempfile

# El entorno se fija antes de importar la aplicación, que lo lee al cargarse. Tiene
# prioridad sobre backend/.env: las pruebas no tocan los datos de desarrollo ni envían correos.
_TEMPORAL = tempfile.mkdtemp(prefix="piar-tests-").replace("\\", "/")
os.environ.update({
    "DATABASE_URL": f"sqlite:///{_TEMPORAL}/pruebas.db",
    "UPLOAD_FOLDER": f"{_TEMPORAL}/uploads",
    "BACKUP_FOLDER": f"{_TEMPORAL}/backups",
    "AGENT_DATA_DIR": f"{_TEMPORAL}/agent",
    "SECRET_KEY": "solo-para-pruebas",
    "SMTP_SERVER": "",
    "OPENAI_API_KEY": "",
})

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event

from app.database.db import Base, SessionLocal, engine
from app.main import app


@event.listens_for(engine, "connect")
def _sin_esperar_al_disco(conexion, _):
    """La base es desechable: no hace falta asegurar cada escritura."""
    conexion.execute("PRAGMA synchronous=OFF")


def pytest_unconfigure(config):
    engine.dispose()
    shutil.rmtree(_TEMPORAL, ignore_errors=True)


@pytest.fixture
def anyio_backend():
    return "asyncio"


@pytest.fixture(autouse=True)
def _base_de_datos_vacia():
    Base.metadata.create_all(engine)
    yield
    app.dependency_overrides.clear()
    Base.metadata.drop_all(engine)


@pytest.fixture
def db():
    sesion = SessionLocal()
    yield sesion
    sesion.close()


@pytest.fixture
def client():
    """Cliente sin arranque de la aplicación: ni migraciones ni tareas programadas."""
    return TestClient(app)
