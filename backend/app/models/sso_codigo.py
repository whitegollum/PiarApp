"""Códigos de un solo uso con los que otra web (Robots) comprueba quién ha entrado en PiarApp"""
from sqlalchemy import Column, DateTime, ForeignKey, Integer, String, Text

from app.database.db import Base


class SsoCodigo(Base):
    """Se borra al canjearlo. No entra en las copias de seguridad."""

    __tablename__ = "sso_codigos"

    codigo_hash = Column(String(64), primary_key=True)  # el código en claro no se guarda
    usuario_id = Column(Integer, ForeignKey("usuarios.id", ondelete="CASCADE"), nullable=False)
    redirect_uri = Column(Text, nullable=False)
    code_challenge = Column(String(43), nullable=False)
    caduca_en = Column(DateTime(timezone=True), nullable=False, index=True)
