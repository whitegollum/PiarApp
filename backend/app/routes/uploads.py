import uuid
from io import BytesIO
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Request
from PIL import Image
from app.config import settings
from app.models.usuario import Usuario
from app.dependencies import get_current_user

router = APIRouter()

# Extensión según el contenido. MPO es el JPEG de varias tomas que hacen algunos móviles.
EXTENSIONES = {"JPEG": ".jpg", "MPO": ".jpg", "PNG": ".png", "GIF": ".gif", "WEBP": ".webp"}
IMAGES_DIR = Path(settings.upload_folder) / "images"


def _extension_real(contenido: bytes) -> str:
    """Comprueba que es una imagen. El nombre y el tipo los declara quien sube: con ellos
    se podía publicar una página HTML en nuestro dominio y robar sesiones."""
    try:
        with Image.open(BytesIO(contenido), formats=["JPEG", "PNG", "GIF", "WEBP"]) as imagen:
            imagen.verify()
            return EXTENSIONES[imagen.format]
    except Exception:  # Pillow lanza errores muy distintos con archivos dañados o maliciosos
        raise HTTPException(400, "El archivo no es una imagen válida. Usa JPG, PNG, GIF o WEBP.")


@router.post("/upload/imagen")
async def upload_imagen(
    request: Request,
    file: UploadFile = File(...),
    current_user: Usuario = Depends(get_current_user),
):
    content = await file.read(settings.max_upload_size + 1)
    if len(content) > settings.max_upload_size:
        raise HTTPException(400, f"El archivo supera el límite de {settings.max_upload_size // 1024 // 1024} MB.")

    ext = _extension_real(content)
    IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    filename = f"{uuid.uuid4().hex}{ext}"
    dest = IMAGES_DIR / filename
    dest.write_bytes(content)

    base = str(request.base_url).rstrip("/")
    return {"url": f"{base}/uploads/images/{filename}"}
