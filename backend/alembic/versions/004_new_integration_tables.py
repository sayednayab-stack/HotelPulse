"""Create integration tables: trends, competitor_rates, mobility_signals.

Revision ID: 004
Revises: 003
Create Date: 2026-06-02
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSON

revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── Table: trends (Google Trends data) ───────────────────────────────
    op.create_table(
        "trends",
        sa.Column("id", UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("keyword", sa.String(200), nullable=False, index=True),
        sa.Column("city", sa.String(100), nullable=False, index=True),
        sa.Column("score", sa.Integer, nullable=False),
        sa.Column("week_start", sa.Date, nullable=False, index=True),
        sa.Column("is_rising", sa.Boolean, nullable=False,
                  server_default=sa.text("false")),
        sa.Column("raw_data", JSON, nullable=True),
        sa.Column(
            "created_at", sa.DateTime(timezone=False),
            nullable=False, server_default=sa.text("now()"),
        ),
    )

    op.create_index(
        "ix_trends_city_keyword", "trends",
        ["city", "keyword"],
    )
    op.create_index(
        "ix_trends_rising_week", "trends",
        ["is_rising", "week_start"],
    )

    # ── Table: competitor_rates (OTA pricing data) ──────────────────────
    op.create_table(
        "competitor_rates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("source", sa.String(50), nullable=False, server_default="makemytrip"),
        sa.Column("hotel_name", sa.String(200), nullable=False),
        sa.Column("city", sa.String(100), nullable=False, index=True),
        sa.Column("room_type", sa.String(100), nullable=True),
        sa.Column("price", sa.Float, nullable=False),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column("availability_pct", sa.Float, nullable=True),
        sa.Column("check_in_date", sa.Date, nullable=False),
        sa.Column("check_out_date", sa.Date, nullable=True),
        sa.Column(
            "scraped_at", sa.DateTime(timezone=False),
            nullable=False, server_default=sa.text("now()"), index=True,
        ),
        sa.Column("raw_data", JSON, nullable=True),
    )

    op.create_index(
        "ix_competitor_rates_city_scraped", "competitor_rates",
        ["city", "scraped_at"],
    )
    op.create_index(
        "ix_competitor_rates_hotel_city", "competitor_rates",
        ["hotel_name", "city"],
    )

    # ── Table: mobility_signals (Uber surge data) ───────────────────────
    op.create_table(
        "mobility_signals",
        sa.Column("id", UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("source", sa.String(50), nullable=False, server_default="uber"),
        sa.Column("city", sa.String(100), nullable=False, index=True),
        sa.Column("route_name", sa.String(200), nullable=False,
                  server_default="airport_to_city_centre"),
        sa.Column("surge_multiplier", sa.Float, nullable=False),
        sa.Column("estimated_low_price", sa.Float, nullable=True),
        sa.Column("estimated_high_price", sa.Float, nullable=True),
        sa.Column("duration_seconds", sa.Integer, nullable=True),
        sa.Column("distance_km", sa.Float, nullable=True),
        sa.Column("product_type", sa.String(50), nullable=True),
        sa.Column(
            "fetched_at", sa.DateTime(timezone=False),
            nullable=False, server_default=sa.text("now()"), index=True,
        ),
        sa.Column("raw_data", JSON, nullable=True),
    )

    op.create_index(
        "ix_mobility_signals_city_route", "mobility_signals",
        ["city", "route_name"],
    )
    op.create_index(
        "ix_mobility_signals_surge_fetched", "mobility_signals",
        ["surge_multiplier", "fetched_at"],
    )


def downgrade() -> None:
    op.drop_table("mobility_signals")
    op.drop_table("competitor_rates")
    op.drop_table("trends")
