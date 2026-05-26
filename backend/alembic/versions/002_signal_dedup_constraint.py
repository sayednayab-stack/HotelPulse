"""Add signal deduplication unique constraint and clean existing duplicates.

Revision ID: 002
Revises: 001
Create Date: 2026-05-26
"""

from typing import Sequence, Union
from alembic import op
from sqlalchemy import text

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    conn = op.get_bind()

    # ── Step 1: remove duplicate rows ────────────────────────────────────────
    # Keep the earliest-inserted signal for each (source_id, title, city, date)
    # combination. Works on both SQLite (3.25+) and PostgreSQL via a nested
    # subquery with ROW_NUMBER() window function.
    conn.execute(text("""
        DELETE FROM signals
        WHERE id IN (
            SELECT id FROM (
                SELECT id,
                       ROW_NUMBER() OVER (
                           PARTITION BY
                               source_id,
                               title,
                               COALESCE(city, ''),
                               COALESCE(CAST(event_start_date AS TEXT), '')
                           ORDER BY created_at ASC
                       ) AS rn
                FROM signals
            ) ranked
            WHERE rn > 1
        )
    """))

    # ── Step 2: add unique constraint (batch mode handles SQLite) ─────────────
    with op.batch_alter_table("signals", schema=None) as batch_op:
        batch_op.create_unique_constraint(
            "uq_signal_source_title_city_date",
            ["source_id", "title", "city", "event_start_date"],
        )


def downgrade() -> None:
    with op.batch_alter_table("signals", schema=None) as batch_op:
        batch_op.drop_constraint("uq_signal_source_title_city_date", type_="unique")
