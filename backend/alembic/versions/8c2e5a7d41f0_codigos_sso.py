"""Códigos para entrar en Robots con la cuenta de PiarApp

Revision ID: 8c2e5a7d41f0
Revises: 3b1f0c9d27ae
Create Date: 2026-12-29

"""
from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision = '8c2e5a7d41f0'
down_revision = '3b1f0c9d27ae'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'sso_codigos',
        sa.Column('codigo_hash', sa.String(length=64), primary_key=True),
        sa.Column('usuario_id', sa.Integer(), sa.ForeignKey('usuarios.id', ondelete='CASCADE'), nullable=False),
        sa.Column('redirect_uri', sa.Text(), nullable=False),
        sa.Column('code_challenge', sa.String(length=43), nullable=False),
        sa.Column('caduca_en', sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index('ix_sso_codigos_caduca_en', 'sso_codigos', ['caduca_en'])


def downgrade() -> None:
    op.drop_table('sso_codigos')
