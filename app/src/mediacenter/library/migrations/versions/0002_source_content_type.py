"""Add content type (movies, shows, music) to sources.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-08
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | Sequence[str] | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Les sources déjà en base n'ont pas de type : elles deviennent des sources de films.
    with op.batch_alter_table("source", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "content_type",
                sa.Enum(
                    "movies", "shows", "music", name="contenttype", native_enum=False, length=16
                ),
                nullable=False,
                server_default="movies",
            )
        )


def downgrade() -> None:
    with op.batch_alter_table("source", schema=None) as batch_op:
        batch_op.drop_column("content_type")
