"""parent requests by email

Chaque demande d'accès garde l'e-mail saisi par le parent ; elle peut exister sans
bachelier rattaché (e-mail inconnu), pour ne pas révéler l'existence des comptes.

Revision ID: 7956e4328232
Revises: 1a26dc84ac15
Create Date: 2026-12-05 01:19:19.119049
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "7956e4328232"
down_revision: str | None = "1a26dc84ac15"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "parent_student_links", sa.Column("requested_email", sa.String(length=254), nullable=True)
    )
    # Demandes existantes : l'e-mail est celui du bachelier rattaché.
    op.execute(
        "UPDATE parent_student_links SET requested_email = users.email "
        "FROM users WHERE users.id = parent_student_links.student_id"
    )
    op.alter_column("parent_student_links", "requested_email", nullable=False)
    op.alter_column("parent_student_links", "student_id", existing_type=sa.UUID(), nullable=True)
    op.create_unique_constraint(
        "parent_requested_email", "parent_student_links", ["parent_id", "requested_email"]
    )


def downgrade() -> None:
    # Les demandes sans bachelier rattaché ne peuvent pas être conservées.
    op.execute("DELETE FROM parent_student_links WHERE student_id IS NULL")
    op.drop_constraint("parent_requested_email", "parent_student_links", type_="unique")
    op.alter_column("parent_student_links", "student_id", existing_type=sa.UUID(), nullable=False)
    op.drop_column("parent_student_links", "requested_email")
