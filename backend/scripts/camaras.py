#!/usr/bin/env python
"""Cámaras del club, desde el servidor:

    docker compose exec backend python scripts/camaras.py alta 1 --club <slug> --nombre "Pista"
    docker compose exec backend python scripts/camaras.py lista
    docker compose exec backend python scripts/camaras.py simular-limpieza
"""
import argparse
import os
import sys

# Permitir ejecutar desde backend/ con `python scripts/...`
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import app.main  # noqa: F401  Registra todos los modelos
from app.database.db import SessionLocal
from app.models.camara import Camara
from app.services import camaras_config_service, camaras_service
from app.utils.errores import ReglaIncumplida


def main(argumentos: list[str] | None = None) -> None:
    p = argparse.ArgumentParser(description="Cámaras del club")
    ordenes = p.add_subparsers(dest="orden", required=True)
    alta = ordenes.add_parser("alta", help="da de alta una cámara")
    alta.add_argument("numero", type=int, choices=camaras_service.NUMEROS)
    alta.add_argument("--club", required=True, help="nombre corto (slug) del club")
    alta.add_argument("--nombre", required=True)
    alta.add_argument("--origen", choices=("ftp", "desactivada"), default="ftp",
                      help="de dónde salen sus fotos. HTTP se elige en PiarApp, con su dirección")
    alta.add_argument("--conservar-imagenes", action="store_true", help="si ya hay archivadas, son de este club")
    ordenes.add_parser("lista", help="cámaras y su última imagen")
    ordenes.add_parser("simular-limpieza", help="qué borraría la limpieza si se hiciera ahora. No borra nada")
    a = p.parse_args(argumentos)

    with SessionLocal() as db:
        try:
            if a.orden == "alta":
                camara = camaras_config_service.dar_de_alta(
                    db, a.numero, a.club, a.nombre, a.conservar_imagenes, a.origen)
                print(f"Cámara {camara.numero}, «{camara.nombre}», dada de alta")
            elif a.orden == "lista":
                for c in db.query(Camara).order_by(Camara.numero):
                    print(f"{c.numero}  {c.nombre}  {c.origen}  última imagen (UTC): {c.ultima_imagen_en or 'ninguna'}")
            else:
                for r in camaras_service.limpiar(db, simular=True):
                    print(f"\nCámara {r.numero}: borraría {r.borradas} de {r.total} imágenes, {r.bytes / 1e9:.2f} GB")
                    for dia, (habia, quedan) in sorted(r.dias.items()):
                        print(f"  {dia:%d/%m/%Y}: de {habia} quedan {quedan}")
        except (ReglaIncumplida, RuntimeError) as error:
            sys.exit(str(error))


if __name__ == "__main__":
    main()
