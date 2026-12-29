"""Deja dos roles de club: administrador y socio

Revision ID: 3b1f0c9d27ae
Revises: 175a4cee737c
Create Date: 2026-12-29

"""
from alembic import op


# revision identifiers, used by Alembic.
revision = '3b1f0c9d27ae'
down_revision = '175a4cee737c'
branch_labels = None
depends_on = None


def upgrade() -> None:
    for tabla in ('miembro_club', 'invitaciones'):
        # propietario ya tenía permisos de administrador en parte de la aplicación
        op.execute(f"UPDATE {tabla} SET rol = 'administrador' WHERE rol = 'propietario'")
        # El resto no daba ningún permiso especial
        op.execute(f"UPDATE {tabla} SET rol = 'socio' WHERE rol NOT IN ('administrador', 'socio')")


def downgrade() -> None:
    # No se guarda qué rol tenía cada persona. 'socio' también valía en la versión anterior.
    pass
