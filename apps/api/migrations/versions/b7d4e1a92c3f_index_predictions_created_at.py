"""Index predictions.created_at for the newest-first history query

Revision ID: b7d4e1a92c3f
Revises: eac18ad09b0c
Create Date: 2026-11-28 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op


revision: str = 'b7d4e1a92c3f'
down_revision: Union[str, Sequence[str], None] = 'eac18ad09b0c'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_index('ix_predictions_created_at', 'predictions', ['created_at'], if_not_exists=True)


def downgrade() -> None:
    op.drop_index('ix_predictions_created_at', table_name='predictions', if_exists=True)
