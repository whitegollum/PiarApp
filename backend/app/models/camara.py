"""Cámaras del club que envían una imagen por minuto. Las imágenes están en carpetas, no aquí"""
from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.sql import func

from app.database.db import Base


class Camara(Base):
    __tablename__ = "camaras"
    __table_args__ = (
        CheckConstraint("numero IN (1, 2)", name="ck_camaras_numero"),
        CheckConstraint("origen IN ('desactivada', 'ftp', 'http')", name="ck_camaras_origen"),
        CheckConstraint("origen <> 'http' OR url_recogida IS NOT NULL", name="ck_camaras_http_con_url"),
    )

    id = Column(Integer, primary_key=True)
    club_id = Column(Integer, ForeignKey("clubes.id"), nullable=False, index=True)
    numero = Column(Integer, nullable=False, unique=True)  # carpeta en la que sube por FTP y en la que se archiva
    nombre = Column(String(100), nullable=False)
    # De dónde salen sus fotos, una sola vía. Desactivada: ni se archiva ni se enseña
    origen = Column(String(12), nullable=False, default="ftp", server_default="ftp")
    ultima_imagen_en = Column(DateTime(timezone=True), nullable=True)
    # Recogida por URL, con origen http. La dirección se conserva al cambiar de origen
    url_recogida = Column(Text, nullable=True)  # cifrada: suele llevar la clave de la cámara
    recogida_intento_en = Column(DateTime(timezone=True), nullable=True)
    recogida_error = Column(String(200), nullable=True)  # del último intento; vacío si fue bien
    created_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now())
    updated_at = Column(DateTime(timezone=True), nullable=False, server_default=func.now(), onupdate=func.now())
