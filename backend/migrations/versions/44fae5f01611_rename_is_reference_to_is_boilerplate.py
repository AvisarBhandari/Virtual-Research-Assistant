"""rename is_reference to is_boilerplate

Revision ID: 44fae5f01611
Revises: f137431ec06f
Create Date: 2027-01-01 17:03:26.815337

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '44fae5f01611'
down_revision: Union[str, Sequence[str], None] = 'f137431ec06f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # alter_column(new_column_name=...) keeps the data; autogenerate would drop and re-add.
    op.alter_column("document_chunks", "is_reference", new_column_name="is_boilerplate")


def downgrade() -> None:
    op.alter_column("document_chunks", "is_boilerplate", new_column_name="is_reference")