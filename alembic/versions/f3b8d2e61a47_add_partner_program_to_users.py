"""add_partner_program_to_users

Marks members who come through a third-party access program (WellHub, formerly
7card, or ESX). They pay the partner rather than us, so they hold no Membership
row, but may still book classes. NULL means a regular member.

Revision ID: f3b8d2e61a47
Revises: c1f7a92b40d3
Create Date: 2026-11-01 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = 'f3b8d2e61a47'
down_revision: Union[str, None] = 'c1f7a92b40d3'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column('users', sa.Column('partner_program', sa.String(length=20), nullable=True))


def downgrade() -> None:
    op.drop_column('users', 'partner_program')
