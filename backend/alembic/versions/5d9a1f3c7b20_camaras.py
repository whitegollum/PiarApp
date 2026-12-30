"""Cámaras que envían una imagen por minuto

Revision ID: 5d9a1f3c7b20
Revises: 8c2e5a7d41f0
Create Date: 2026-12-30

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '5d9a1f3c7b20'
down_revision = '8c2e5a7d41f0'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'camaras',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('club_id', sa.Integer(), sa.ForeignKey('clubes.id'), nullable=False),
        sa.Column('numero', sa.Integer(), nullable=False, unique=True),
        sa.Column('nombre', sa.String(length=100), nullable=False),
        sa.Column('activa', sa.Boolean(), nullable=False),
        sa.Column('ultima_imagen_en', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint('numero IN (1, 2)', name='ck_camaras_numero'),
    )
    op.create_index('ix_camaras_club_id', 'camaras', ['club_id'])


def downgrade() -> None:
    op.drop_table('camaras')
