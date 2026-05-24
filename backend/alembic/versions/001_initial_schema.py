"""Initial schema — HotelPulse core tables.

Revision ID: 001
Revises:
Create Date: 2025-06-19
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSON

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ── PostgreSQL Enums ──────────────────────────────────────────────────────


def create_enums() -> None:
    """Create custom enum types used across the schema."""
    sa.Enum(
        "sports",
        "festival",
        "wedding",
        "academic",
        "corporate",
        "tourism",
        "infrastructure",
        "geopolitical",
        "social_media",
        "health",
        "weather",
        "business",
        "other",
        name="signalcategory",
    ).create(op.get_bind())

    sa.Enum(
        "high",
        "medium",
        "low",
        name="confidencelevel",
    ).create(op.get_bind())

    sa.Enum(
        "pricing",
        "staffing",
        "inventory",
        "supplies",
        "guest_service",
        name="actioncategory",
    ).create(op.get_bind())

    sa.Enum(
        "confirmed",
        "cancelled",
        "no_show",
        "checked_in",
        "checked_out",
        name="bookingstatus",
    ).create(op.get_bind())

    sa.Enum(
        "direct",
        "ota",
        "corporate",
        "gds",
        "other",
        name="bookingchannel",
    ).create(op.get_bind())


def drop_enums() -> None:
    """Drop custom enum types (in reverse dependency order)."""
    sa.Enum(name="bookingchannel").drop(op.get_bind())
    sa.Enum(name="bookingstatus").drop(op.get_bind())
    sa.Enum(name="actioncategory").drop(op.get_bind())
    sa.Enum(name="confidencelevel").drop(op.get_bind())
    sa.Enum(name="signalcategory").drop(op.get_bind())


# ── Tables ────────────────────────────────────────────────────────────────


def create_properties_table() -> None:
    op.create_table(
        "properties",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column("brand", sa.String(100), nullable=True),
        sa.Column("chain_group", sa.String(100), nullable=True),
        sa.Column("city", sa.String(100), nullable=False, index=True),
        sa.Column("state", sa.String(100), nullable=False),
        sa.Column("country", sa.String(100), nullable=False, server_default="India"),
        sa.Column("latitude", sa.Float, nullable=True),
        sa.Column("longitude", sa.Float, nullable=True),
        sa.Column("tier", sa.String(20), nullable=True),
        sa.Column("total_rooms", sa.Integer, nullable=False),
        sa.Column("room_categories", JSON, nullable=True),
        sa.Column("avg_room_rate", sa.Float, nullable=True),
        sa.Column("star_rating", sa.Integer, nullable=True),
        sa.Column("timezone", sa.String(50), nullable=False, server_default="Asia/Kolkata"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("property_metadata", JSON, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )


def create_signal_sources_table() -> None:
    op.create_table(
        "signal_sources",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("name", sa.String(100), nullable=False, unique=True),
        sa.Column("source_type", sa.String(50), nullable=False),
        sa.Column(
            "category",
            sa.Enum("sports", "festival", "wedding", "academic", "corporate",
                     "tourism", "infrastructure", "geopolitical", "social_media",
                     "health", "weather", "business", "other",
                     name="signalcategory", create_type=False),
            nullable=False,
        ),
        sa.Column("config", JSON, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("last_polled_at", sa.DateTime(timezone=False), nullable=True),
        sa.Column("poll_interval_minutes", sa.Integer, nullable=False, server_default="60"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=sa.text("now()"),
        ),
    )


def create_signals_table() -> None:
    op.create_table(
        "signals",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("source_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column(
            "category",
            sa.Enum("sports", "festival", "wedding", "academic", "corporate",
                     "tourism", "infrastructure", "geopolitical", "social_media",
                     "health", "weather", "business", "other",
                     name="signalcategory", create_type=False),
            nullable=False,
            index=True,
        ),
        sa.Column("title", sa.String(300), nullable=False),
        sa.Column("description", sa.Text, nullable=True),
        sa.Column("url", sa.String(500), nullable=True),
        sa.Column("city", sa.String(100), nullable=True, index=True),
        sa.Column("state", sa.String(100), nullable=True),
        sa.Column("country", sa.String(100), nullable=False, server_default="India"),
        sa.Column("event_start_date", sa.DateTime(timezone=False), nullable=True, index=True),
        sa.Column("event_end_date", sa.DateTime(timezone=False), nullable=True),
        sa.Column(
            "detected_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=sa.text("now()"),
            index=True,
        ),
        sa.Column("expected_impact_pct", sa.Float, nullable=True),
        sa.Column("confidence", sa.Float, nullable=True),
        sa.Column("signal_strength", sa.Integer, nullable=True),
        sa.Column("raw_data", JSON, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["source_id"],
            ["signal_sources.id"],
            name="fk_signals_source_id",
        ),
    )


def create_forecasts_table() -> None:
    op.create_table(
        "forecasts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("property_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("spike_summary", sa.Text, nullable=False),
        sa.Column(
            "confidence_level",
            sa.Enum("high", "medium", "low", name="confidencelevel", create_type=False),
            nullable=False,
        ),
        sa.Column("confidence_pct", sa.Float, nullable=False),
        sa.Column("predicted_start", sa.DateTime(timezone=False), nullable=False),
        sa.Column("predicted_peak", sa.DateTime(timezone=False), nullable=True),
        sa.Column("predicted_end", sa.DateTime(timezone=False), nullable=False),
        sa.Column("lead_time_days", sa.Integer, nullable=False),
        sa.Column("expected_occupancy_lift_pct", sa.Float, nullable=False),
        sa.Column("expected_occupancy_peak_pct", sa.Float, nullable=False),
        sa.Column("baseline_occupancy_pct", sa.Float, nullable=False),
        sa.Column("revpar_impact_estimate", sa.Float, nullable=True),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("is_actioned", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column("forecast_metadata", JSON, nullable=True),
        sa.Column("explanation", sa.Text, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["properties.id"],
            name="fk_forecasts_property_id",
        ),
    )


def create_forecast_actions_table() -> None:
    op.create_table(
        "forecast_actions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("forecast_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column(
            "category",
            sa.Enum("pricing", "staffing", "inventory", "supplies", "guest_service",
                     name="actioncategory", create_type=False),
            nullable=False,
        ),
        sa.Column("action_text", sa.Text, nullable=False),
        sa.Column("priority", sa.Integer, nullable=False, server_default="1"),
        sa.Column("is_completed", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["forecast_id"],
            ["forecasts.id"],
            name="fk_forecast_actions_forecast_id",
            ondelete="CASCADE",
        ),
    )


def create_forecast_signal_links_table() -> None:
    op.create_table(
        "forecast_signal_links",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("forecast_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("signal_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("weight", sa.Float, nullable=False, server_default="1.0"),
        sa.ForeignKeyConstraint(
            ["forecast_id"],
            ["forecasts.id"],
            name="fk_fsl_forecast_id",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["signal_id"],
            ["signals.id"],
            name="fk_fsl_signal_id",
            ondelete="CASCADE",
        ),
    )


def create_bookings_table() -> None:
    op.create_table(
        "bookings",
        sa.Column("id", UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("property_id", UUID(as_uuid=True), nullable=False, index=True),
        sa.Column("guest_city", sa.String(100), nullable=True),
        sa.Column("guest_state", sa.String(100), nullable=True),
        sa.Column("guest_country", sa.String(100), nullable=False, server_default="India"),
        sa.Column("traveler_type", sa.String(50), nullable=True),
        sa.Column("booking_date", sa.Date, nullable=False, index=True),
        sa.Column("check_in_date", sa.Date, nullable=False, index=True),
        sa.Column("check_out_date", sa.Date, nullable=False),
        sa.Column("nights", sa.Integer, nullable=False),
        sa.Column("rooms", sa.Integer, nullable=False, server_default="1"),
        sa.Column("room_category", sa.String(50), nullable=True),
        sa.Column("adults", sa.Integer, nullable=False, server_default="1"),
        sa.Column("room_rate", sa.Float, nullable=True),
        sa.Column("total_amount", sa.Float, nullable=True),
        sa.Column("currency", sa.String(3), nullable=False, server_default="INR"),
        sa.Column(
            "booking_channel",
            sa.Enum("direct", "ota", "corporate", "gds", "other",
                     name="bookingchannel", create_type=False),
            nullable=True,
        ),
        sa.Column(
            "status",
            sa.Enum("confirmed", "cancelled", "no_show", "checked_in", "checked_out",
                     name="bookingstatus", create_type=False),
            nullable=False,
            server_default="confirmed",
        ),
        sa.Column("lead_time_days", sa.Integer, nullable=True),
        sa.Column("is_weekend", sa.Boolean, nullable=True),
        sa.Column("is_holiday", sa.Boolean, nullable=True),
        sa.Column("is_event_related", sa.Boolean, nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=False),
            nullable=False,
            server_default=sa.text("now()"),
        ),
        sa.ForeignKeyConstraint(
            ["property_id"],
            ["properties.id"],
            name="fk_bookings_property_id",
        ),
    )


# ── Additional Indexes ────────────────────────────────────────────────────


def create_indexes() -> None:
    """Create composite indexes for common query patterns."""
    # Forecasts: property + timing lookups
    op.create_index("ix_forecasts_property_timing", "forecasts", ["property_id", "predicted_start"])
    op.create_index("ix_forecasts_active_period", "forecasts", ["is_active", "predicted_end"])

    # Signals: category + city + timing
    op.create_index("ix_signals_category_city", "signals", ["category", "city"])
    op.create_index("ix_signals_event_timing", "signals", ["event_start_date", "event_end_date"])

    # Bookings: property + date range lookups
    op.create_index("ix_bookings_property_checkin", "bookings", ["property_id", "check_in_date"])
    op.create_index("ix_bookings_property_booking", "bookings", ["property_id", "booking_date"])

    # Signal sources: category + active
    op.create_index("ix_signal_sources_category_active", "signal_sources", ["category", "is_active"])


# ── Auto-update trigger for updated_at ────────────────────────────────────


def create_updated_at_trigger() -> None:
    """Create a trigger function to auto-update `updated_at` columns."""
    op.execute(
        """
        CREATE OR REPLACE FUNCTION update_updated_at_column()
        RETURNS TRIGGER AS $$
        BEGIN
            NEW.updated_at = NOW();
            RETURN NEW;
        END;
        $$ LANGUAGE plpgsql;
        """
    )

    for table in ("properties", "forecasts"):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_updated_at
                BEFORE UPDATE ON {table}
                FOR EACH ROW
                EXECUTE FUNCTION update_updated_at_column();
            """
        )


def drop_updated_at_trigger() -> None:
    for table in ("properties", "forecasts"):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_updated_at ON {table};")
    op.execute("DROP FUNCTION IF EXISTS update_updated_at_column();")


# ── Migration Entry Points ────────────────────────────────────────────────


def upgrade() -> None:
    create_enums()
    create_properties_table()
    create_signal_sources_table()
    create_signals_table()
    create_forecasts_table()
    create_forecast_actions_table()
    create_forecast_signal_links_table()
    create_bookings_table()
    create_indexes()
    create_updated_at_trigger()


def downgrade() -> None:
    drop_updated_at_trigger()
    op.drop_table("forecast_signal_links")
    op.drop_table("forecast_actions")
    op.drop_table("forecasts")
    op.drop_table("bookings")
    op.drop_table("signals")
    op.drop_table("signal_sources")
    op.drop_table("properties")
    drop_enums()
