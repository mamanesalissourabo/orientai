"""institution cities

Revision ID: 5d1e9a7c3b21
Revises: 063b20c5a822
Create Date: 2026-12-05 20:00:00.000000
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5d1e9a7c3b21"
down_revision: str | None = "063b20c5a822"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "institutions",
        sa.Column("cities", sa.JSON(), nullable=False, server_default=sa.text("'[]'")),
    )
    # Fiches existantes : leur ville unique (le prochain import complète les réseaux d'écoles).
    op.execute(
        "UPDATE institutions SET cities = json_array(city) WHERE city IS NOT NULL"
        if op.get_bind().dialect.name == "sqlite"
        else "UPDATE institutions SET cities = json_build_array(city) WHERE city IS NOT NULL"
    )


def downgrade() -> None:
    op.drop_column("institutions", "cities")
