"""Da de alta una cámara o le cambia la contraseña: python nueva_camara.py 1 [--cambiar]"""
import argparse
import json
import os
import secrets
from pathlib import Path

from config import desde_entorno
from usuarios import CARPETAS, leer, resumir

# Sin caracteres que se confundan al copiarla a mano en la cámara
LETRAS = "abcdefghijkmnpqrstuvwxyzABCDEFGHJKLMNPQRSTUVWXYZ23456789"


def guardar(ruta: Path, carpeta: str, cambiar: bool = False) -> tuple[str, str]:
    """Devuelve usuario y contraseña. La contraseña no se guarda: solo su resumen."""
    datos = leer(ruta) if ruta.exists() else {}
    usuario = f"camara{carpeta}"
    if usuario in datos and not cambiar:
        raise SystemExit(f"{usuario} ya existe. Para cambiar su contraseña, añade --cambiar")
    clave, sal = "".join(secrets.choice(LETRAS) for _ in range(16)), secrets.token_bytes(16)
    datos[usuario] = {"carpeta": carpeta, "sal": sal.hex(), "clave": resumir(clave, sal)}
    temporal = ruta.with_suffix(".nuevo")
    temporal.unlink(missing_ok=True)
    with open(os.open(temporal, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), "w", encoding="utf-8") as f:
        json.dump(datos, f, indent=2)
    os.replace(temporal, ruta)
    return usuario, clave


def main() -> None:
    p = argparse.ArgumentParser(description="Da de alta una cámara en el servidor FTP")
    p.add_argument("carpeta", choices=CARPETAS)
    p.add_argument("--cambiar", action="store_true", help="cambia la contraseña de una cámara que ya existe")
    a = p.parse_args()
    usuario, clave = guardar(desde_entorno().usuarios, a.carpeta, a.cambiar)
    print(f"Usuario:    {usuario}\nContraseña: {clave}\nCarpeta:    /{a.carpeta}\n")
    print("Cópiala ahora en la cámara: no se puede volver a ver.")


if __name__ == "__main__":
    main()
