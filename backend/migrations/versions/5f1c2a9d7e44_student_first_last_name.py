"""student first and last name

Revision ID: 5f1c2a9d7e44
Revises: cab57fa910c1
Create Date: 2026-12-02 09:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "5f1c2a9d7e44"
down_revision: str | None = "cab57fa910c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def split_full_name(name: str) -> tuple[str, str]:
    """Split a full name on whitespace: the last word is the last name.

    "Cher" -> ("Cher", ""); "Mary Ann Smith" -> ("Mary Ann", "Smith").
    """
    parts = name.split()
    if len(parts) <= 1:
        return (parts[0] if parts else "", "")
    return (" ".join(parts[:-1]), parts[-1])


def upgrade() -> None:
    op.add_column("students", sa.Column("first_name", sa.String(length=120), nullable=True))
    op.add_column("students", sa.Column("last_name", sa.String(length=120), nullable=True))

    bind = op.get_bind()
    for student_id, name in bind.execute(sa.text("SELECT id, name FROM students")).all():
        first, last = split_full_name(name)
        bind.execute(
            sa.text("UPDATE students SET first_name = :first, last_name = :last WHERE id = :id"),
            {"first": first, "last": last, "id": student_id},
        )

    op.alter_column("students", "first_name", existing_type=sa.String(length=120), nullable=False)
    op.alter_column(
        "students",
        "last_name",
        existing_type=sa.String(length=120),
        server_default="",
        nullable=False,
    )
    op.drop_column("students", "name")


def downgrade() -> None:
    op.add_column("students", sa.Column("name", sa.String(length=120), nullable=True))
    op.execute("UPDATE students SET name = trim(first_name || ' ' || last_name)")
    op.alter_column("students", "name", existing_type=sa.String(length=120), nullable=False)
    op.drop_column("students", "last_name")
    op.drop_column("students", "first_name")
