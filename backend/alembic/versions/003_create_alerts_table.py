"""Create alerts table for demand surge warnings and advisories.

Revision ID: 003
Revises: 002
Create Date: 2026-06-01
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSON

revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create enum types for PostgreSQL
    sa.Enum(
        "critical", "high", "medium", "low",
        name="alertseverity",
    ).create(op.get_bind())

    sa.Enum(
        "surge", "weather_advisory", "event_signal", "system",
        name="alertcategory",
    ).create(op.get_bind())

    op.create_table(
        "alerts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True,
                  server_default=sa.text("gen_random_uuid()")),
        sa.Column("signal_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("forecast_id", UUID(as_uuid=True), nullable=True, index=True),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column(
            "severity",
            sa.Enum("critical", "high", "medium", "low",
                     name="alertseverity", create_type=False),
            nullable=False, index=True,
        ),
        sa.Column(
            "category",
            sa.Enum("surge", "weather_advisory", "event_signal", "system",
                     name="alertcategory", create_type=False),
            nullable=False, index=True,
        ),
        sa.Column("confidence_pct", sa.Float, nullable=False),
        sa.Column("city", sa.String(100), nullable=True, index=True),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("expected_impact_pct", sa.Float, nullable=True),
        sa.Column("is_acknowledged", sa.Boolean, nullable=False,
                  server_default=sa.text("false"), index=True),
        sa.Column("acknowledged_at", sa.DateTime(timezone=False), nullable=True),
        sa.Column("generated_at", sa.DateTime(timezone=False), nullable=False,
                  server_default=sa.text("now()"), index=True),
        sa.Column("expires_at", sa.DateTime(timezone=False), nullable=True),
        sa.Column("extra_data", JSON, nullable=True),
        sa.ForeignKeyConstraint(
            ["signal_id"], ["signals.id"],
            name="fk_alerts_signal_id", ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["forecast_id"], ["forecasts.id"],
            name="fk_alerts_forecast_id", ondelete="SET NULL",
        ),
    )

    # Composite indexes for common query patterns
    op.create_index("ix_alerts_severity_acknowledged", "alerts",
                    ["severity", "is_acknowledged"])
    op.create_index("ix_alerts_city_generated", "alerts",
                    ["city", "generated_at"])


def downgrade() -> None:
    op.drop_index("ix_alerts_city_generated")
    op.drop_index("ix_alerts_severity_acknowledged")
    op.drop_table("alerts")
    sa.Enum(name="alertcategory").drop(op.get_bind())
    sa.Enum(name="alertseverity").drop(op.get_bind())
