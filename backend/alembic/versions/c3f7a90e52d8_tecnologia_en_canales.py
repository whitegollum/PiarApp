"""Tecnología de vídeo, analógica o digital, de quien está en un canal

Revision ID: c3f7a90e52d8
Revises: a4d86f1b3e57
Create Date: 2026-12-31

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'c3f7a90e52d8'
down_revision = 'a4d86f1b3e57'
branch_labels = None
depends_on = None

TABLAS = ('canal_ocupaciones', 'invitado_sesiones')


def upgrade() -> None:
    for nombre in TABLAS:
        with op.batch_alter_table(nombre) as tabla:
            tabla.add_column(sa.Column('tecnologia', sa.String(length=10), nullable=True))
            tabla.create_check_constraint(f'ck_{nombre}_tecnologia', "tecnologia IN ('analogico', 'digital')")


def downgrade() -> None:
    for nombre in TABLAS:
        with op.batch_alter_table(nombre) as tabla:
            tabla.drop_constraint(f'ck_{nombre}_tecnologia', type_='check')
            tabla.drop_column('tecnologia')
