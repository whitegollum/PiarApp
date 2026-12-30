"""Un solo origen por cámara: desactivada, FTP o HTTP

Revision ID: a4d86f1b3e57
Revises: 7e4b2c9a6d13
Create Date: 2026-12-30

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = 'a4d86f1b3e57'
down_revision = '7e4b2c9a6d13'
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table('camaras') as tabla:
        tabla.add_column(sa.Column('origen', sa.String(length=12), server_default='ftp', nullable=False))
    op.execute("""
        UPDATE camaras SET origen = CASE
            WHEN NOT activa THEN 'desactivada'
            WHEN recogida_activa AND url_recogida IS NOT NULL THEN 'http'
            ELSE 'ftp' END
    """)
    with op.batch_alter_table('camaras') as tabla:
        tabla.create_check_constraint('ck_camaras_origen', "origen IN ('desactivada', 'ftp', 'http')")
        tabla.create_check_constraint('ck_camaras_http_con_url', "origen <> 'http' OR url_recogida IS NOT NULL")
        tabla.drop_column('activa')
        tabla.drop_column('recogida_activa')


def downgrade() -> None:
    with op.batch_alter_table('camaras') as tabla:
        tabla.add_column(sa.Column('activa', sa.Boolean(), server_default=sa.true(), nullable=False))
        tabla.add_column(sa.Column('recogida_activa', sa.Boolean(), server_default=sa.false(), nullable=False))
    op.execute("UPDATE camaras SET activa = (origen <> 'desactivada'), recogida_activa = (origen = 'http')")
    with op.batch_alter_table('camaras') as tabla:
        tabla.alter_column('activa', existing_type=sa.Boolean(), existing_nullable=False, server_default=None)
        tabla.drop_constraint('ck_camaras_http_con_url', type_='check')
        tabla.drop_constraint('ck_camaras_origen', type_='check')
        tabla.drop_column('origen')
