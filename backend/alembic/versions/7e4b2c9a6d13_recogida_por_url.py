"""Recogida de imágenes de las cámaras por URL

Revision ID: 7e4b2c9a6d13
Revises: 5d9a1f3c7b20
Create Date: 2026-12-30

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '7e4b2c9a6d13'
down_revision = '5d9a1f3c7b20'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('camaras') as tabla:
        tabla.add_column(sa.Column('url_recogida', sa.Text(), nullable=True))
        tabla.add_column(sa.Column('recogida_activa', sa.Boolean(), server_default=sa.false(), nullable=False))
        tabla.add_column(sa.Column('recogida_intento_en', sa.DateTime(timezone=True), nullable=True))
        tabla.add_column(sa.Column('recogida_error', sa.String(length=200), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table('camaras') as tabla:
        for columna in ('recogida_error', 'recogida_intento_en', 'recogida_activa', 'url_recogida'):
            tabla.drop_column(columna)
