import asyncio
from datetime import datetime

import httpx
import pytest

from app.main import app
from app.schemas.socio import SocioCreate, SocioUpdate


@pytest.fixture
def anyio_backend():
    return "asyncio"


async def _post(ruta, datos):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        # Sin límite, una regresión dejaría la prueba colgada
        return await asyncio.wait_for(client.post(ruta, json=datos), timeout=5)


@pytest.mark.anyio
async def test_error_de_validacion_responde_422(caplog):
    clave = "secreta-123"
    response = await _post("/api/auth/registro", {"email": "no-es-un-email", "password": clave})
    assert response.status_code == 422
    assert any(e["loc"][-1] == "email" for e in response.json()["detail"])
    assert clave not in caplog.text


@pytest.mark.parametrize("valor", ["1990-05-04", "1990-05-04T00:00:00"])
def test_fecha_nacimiento_con_y_sin_hora(valor):
    esperada = datetime(1990, 5, 4)
    socio = SocioCreate(nombre="Ana", email="ana@example.com", club_id=1, usuario_id=1, fecha_nacimiento=valor)
    assert socio.fecha_nacimiento == esperada
    assert SocioUpdate(fecha_nacimiento=valor).fecha_nacimiento == esperada
