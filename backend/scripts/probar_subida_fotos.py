"""Prueba la subida de fotos (POST /api/upload/imagen) contra un PiarApp en marcha.

    backend/.venv/Scripts/python backend/scripts/probar_subida_fotos.py                  # fotos generadas
    backend/.venv/Scripts/python backend/scripts/probar_subida_fotos.py foto1.jpg ...    # fotos propias
    backend/.venv/Scripts/python backend/scripts/probar_subida_fotos.py --sin-sesion     # solo lo que no necesita cuenta

Pide el correo y la contraseña al arrancar. También los lee de PIAR_EMAIL y PIAR_PASSWORD.
Las fotos aceptadas se quedan en el servidor: la API no permite borrarlas.
"""
import argparse
import getpass
import os
import sys
import time
from io import BytesIO
from pathlib import Path
from urllib.parse import urlsplit

import httpx
from PIL import Image

# Por IP no funciona: Traefik elige la aplicación por el dominio
SERVIDOR = "https://app2.cerdosvoladores.org"
LIMITE = 5 * 1024 * 1024  # max_upload_size en app/config.py
ESPERA = 60

fallos = 0


def comprobar(nombre: str, bien: bool, detalle: str = "") -> bool:
    global fallos
    fallos += not bien
    print(f"[{'OK' if bien else 'FALLO'}] {nombre}{': ' + detalle if detalle else ''}")
    return bien


def foto(formato: str) -> bytes:
    salida = BytesIO()
    Image.linear_gradient("L").resize((640, 480)).convert("RGB").save(salida, formato)
    return salida.getvalue()


def subir(servidor: str, nombre: str, contenido: bytes, tipo: str, token: str | None = None):
    return httpx.post(
        f"{servidor}/api/upload/imagen",
        files={"file": (nombre, contenido, tipo)},
        headers={"Authorization": f"Bearer {token}"} if token else {},
        timeout=ESPERA,
    )


def iniciar_sesion(servidor: str) -> str:
    email = os.environ.get("PIAR_EMAIL") or input("Correo: ").strip()
    clave = os.environ.get("PIAR_PASSWORD") or getpass.getpass("Contraseña: ")
    r = httpx.post(
        f"{servidor}/api/auth/login",
        json={"email": email, "password": clave},
        timeout=ESPERA,
    )
    if r.status_code != 200:
        sys.exit(f"No se pudo iniciar sesión ({r.status_code}): {r.text[:200]}")
    return r.json()["tokens"]["access_token"]


def probar_aceptada(servidor: str, token: str, nombre: str, contenido: bytes) -> None:
    inicio = time.perf_counter()
    r = subir(servidor, nombre, contenido, "application/octet-stream", token)
    segundos = time.perf_counter() - inicio
    detalle = f"{r.status_code}, {len(contenido) / 1024:.0f} KB en {segundos:.2f} s"
    if not comprobar(f"subir {nombre}", r.status_code == 200, detalle):
        print(f"        {r.text[:200]}")
        return

    url = r.json()["url"]
    print(f"        {url}")
    if urlsplit(url).scheme != urlsplit(servidor).scheme:
        print("        AVISO: la URL devuelta no usa el mismo protocolo que el servidor")
    # Se descarga de donde se subió, aunque la URL devuelta apunte a otro sitio
    r = httpx.get(servidor + urlsplit(url).path, timeout=ESPERA)
    comprobar(f"descargar {nombre} idéntica", r.status_code == 200 and r.content == contenido, str(r.status_code))


def main() -> int:
    p = argparse.ArgumentParser(description="Prueba la subida de fotos a PiarApp")
    p.add_argument("fotos", nargs="*", type=Path, help="fotos propias; sin ninguna, se generan")
    p.add_argument("--servidor", default=SERVIDOR)
    p.add_argument("--sin-sesion", action="store_true", help="no inicia sesión ni sube nada")
    args = p.parse_args()
    servidor = args.servidor.rstrip("/")
    propias = [(f.name, f.read_bytes()) for f in args.fotos]
    print(f"Servidor: {servidor}\n")

    r = subir(servidor, "prueba.jpg", foto("JPEG"), "image/jpeg")
    comprobar("sin sesión se rechaza", r.status_code == 401, str(r.status_code))
    r = subir(servidor, "prueba.jpg", foto("JPEG"), "image/jpeg", "token-falso")
    comprobar("con token falso se rechaza", r.status_code == 401, str(r.status_code))

    if not args.sin_sesion:
        token = iniciar_sesion(servidor)
        generadas = [(f"prueba.{f.lower()}", foto(f)) for f in ("JPEG", "PNG", "GIF", "WEBP")]
        for nombre, contenido in propias or generadas:
            probar_aceptada(servidor, token, nombre, contenido)

        r = subir(servidor, "falsa.jpg", b"<html><script>1</script></html>", "image/jpeg", token)
        comprobar("HTML disfrazado de foto se rechaza", r.status_code == 400, str(r.status_code))
        grande = foto("JPEG").ljust(LIMITE + 1, b"\0")
        r = subir(servidor, "grande.jpg", grande, "image/jpeg", token)
        # Si el 400 no es por tamaño, la prueba no demuestra nada
        comprobar("más de 5 MB se rechaza", r.status_code == 400 and "límite" in r.text, str(r.status_code))

    print(f"\n{'Todo correcto' if not fallos else f'{fallos} comprobaciones han fallado'}")
    return 1 if fallos else 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (httpx.HTTPError, OSError) as e:
        sys.exit(f"Error: {e}")
