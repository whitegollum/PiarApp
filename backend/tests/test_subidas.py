"""Subida de imágenes: solo entran imágenes de verdad y nada subido puede ejecutarse."""
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image

from app.config import settings
from app.main import app
from app.models.usuario import Usuario
from app.dependencies import get_current_user

HTML = b"<script>alert(1)</script>"


def imagen(formato: str) -> bytes:
    salida = BytesIO()
    Image.new("RGB", (8, 8), "red").save(salida, formato)
    return salida.getvalue()


@pytest.fixture
def subir(client):
    app.dependency_overrides[get_current_user] = lambda: Usuario(id=1)
    return lambda nombre, contenido, tipo="image/png": client.post(
        "/api/upload/imagen", files={"file": (nombre, contenido, tipo)}
    )


@pytest.mark.parametrize("formato, extension", [("JPEG", ".jpg"), ("PNG", ".png"), ("GIF", ".gif"), ("WEBP", ".webp")])
def test_la_extension_sale_del_contenido(client, subir, formato, extension):
    # El nombre y el tipo los declara quien sube: no deciden nada
    respuesta = subir("pagina.html", imagen(formato))
    assert respuesta.status_code == 200
    ruta = respuesta.json()["url"].removeprefix("http://testserver")
    assert ruta.endswith(extension)
    descarga = client.get(ruta)
    assert descarga.status_code == 200
    assert descarga.headers["content-type"].startswith("image/")


@pytest.mark.parametrize("nombre, contenido", [
    ("pagina.html", HTML),
    ("foto.png", HTML),
    ("dibujo.svg", b'<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>'),
    ("cortada.png", imagen("PNG")[:40]),
    ("vacia.png", b""),
])
def test_lo_que_no_es_una_imagen_se_rechaza(subir, nombre, contenido):
    assert subir(nombre, contenido).status_code == 400


def test_limite_de_tamano(subir, monkeypatch):
    monkeypatch.setattr(settings, "max_upload_size", 50)
    assert subir("foto.png", imagen("PNG")).status_code == 400


def test_subir_exige_sesion(client):
    assert client.post("/api/upload/imagen", files={"file": ("a.png", imagen("PNG"), "image/png")}).status_code == 401


def test_un_html_ya_subido_no_puede_ejecutarse(client):
    carpeta = Path(settings.upload_folder) / "images"
    carpeta.mkdir(parents=True, exist_ok=True)
    (carpeta / "antigua.html").write_bytes(HTML)
    respuesta = client.get("/uploads/images/antigua.html")
    assert respuesta.status_code == 200
    assert "sandbox" in respuesta.headers["content-security-policy"]
    assert respuesta.headers["x-content-type-options"] == "nosniff"
