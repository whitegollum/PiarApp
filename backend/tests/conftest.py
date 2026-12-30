"""Preparación común: cada prueba empieza con una base de datos temporal y vacía."""
import os
import secrets
import shutil
import tempfile

from sqlalchemy.engine import make_url

# El entorno se fija antes de importar la aplicación, que lo lee al cargarse. Tiene
# prioridad sobre backend/.env: las pruebas no tocan los datos de desarrollo ni envían correos.
_TEMPORAL = tempfile.mkdtemp(prefix="piar-tests-").replace("\\", "/")
_URL = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{_TEMPORAL}/pruebas.db"
if "pruebas" not in (make_url(_URL).database or ""):
    raise RuntimeError("TEST_DATABASE_URL se vacía en cada prueba: su nombre debe contener 'pruebas'")
os.environ.update({
    "DATABASE_URL": _URL,
    "UPLOAD_FOLDER": f"{_TEMPORAL}/uploads",
    "BACKUP_FOLDER": f"{_TEMPORAL}/backups",
    "AGENT_DATA_DIR": f"{_TEMPORAL}/agent",
    "SECRET_KEY": secrets.token_urlsafe(32),
    "SMTP_SERVER": "",
    "CAMARAS_DIR": "",
    "CAMARAS_CLAVE_CIFRADO": "",
    "CAMARAS_REDES_PERMITIDAS": "",
    "FTP_IP_PUBLICA": "",
    "CAMARAS_LIMPIEZA_SIMULADA": "true",
    "OPENAI_API_KEY": "",
})

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, text

from app.database.db import Base, SessionLocal, engine
from app.database.migrations import run_migrations
from app.main import app


ES_SQLITE = engine.dialect.name == "sqlite"

if ES_SQLITE:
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


def _vaciar():
    tablas = [t.name for t in reversed(Base.metadata.sorted_tables)]
    with engine.begin() as conexion:
        if ES_SQLITE:
            for tabla in tablas:
                conexion.execute(text(f'DELETE FROM "{tabla}"'))
        else:
            # Si una prueba deja una sesión abierta, que falle en vez de esperar para siempre
            conexion.execute(text("SET LOCAL lock_timeout = '10s'"))
            nombres = ", ".join(f'"{t}"' for t in tablas)
            conexion.execute(text(f"TRUNCATE {nombres} RESTART IDENTITY CASCADE"))


@pytest.fixture(scope="session")
def _esquema():
    """Las tablas las crean las migraciones, como en producción, y no los modelos."""
    run_migrations()


@pytest.fixture(autouse=True)
def _base_de_datos_vacia(_esquema):
    _vaciar()
    yield
    app.dependency_overrides.clear()


@pytest.fixture
def db():
    sesion = SessionLocal()
    yield sesion
    sesion.close()


@pytest.fixture
def client():
    """Cliente sin arranque de la aplicación: ni migraciones ni tareas programadas."""
    return TestClient(app)
