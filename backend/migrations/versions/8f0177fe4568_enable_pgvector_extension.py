"""enable pgvector extension

Revision ID: 8f0177fe4568
Revises: e4087e21d8a7
Create Date: 2026-12-31 11:41:37.457840

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8f0177fe4568'
down_revision: Union[str, Sequence[str], None] = 'e4087e21d8a7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Switch on the pgvector extension (needs the pgvector package installed on the server)."""
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")


def downgrade() -> None:
    op.execute("DROP EXTENSION IF EXISTS vector")