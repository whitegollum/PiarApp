"""Funciones compartidas por las pruebas."""
from app.database.db import SessionLocal
from app.models.usuario import Usuario


def hacer_superadmin(email: str) -> None:
    """Solo un superadministrador puede crear clubes."""
    with SessionLocal() as db:
        db.query(Usuario).filter(Usuario.email == email).one().es_superadmin = True
        db.commit()
