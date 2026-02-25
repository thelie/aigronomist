"""initial_schema

Revision ID: 0001
Revises: 
Create Date: 2026-02-24 21:18:39.678706

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable PostGIS extension
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")

    op.create_table(
        "organizations",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "users",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("email", sa.String(255), nullable=False, unique=True),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(20), nullable=False, server_default="farmer"),
        sa.Column("org_id", sa.UUID(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "farms",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("org_id", sa.UUID(), sa.ForeignKey("organizations.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )

    op.create_table(
        "fields",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("farm_id", sa.UUID(), sa.ForeignKey("farms.id"), nullable=False),
        sa.Column("geometry_wkt", sa.Text(), nullable=True),
        sa.Column("area_ha", sa.Float(), nullable=True),
        sa.Column("crop_type", sa.String(100), nullable=True),
        sa.Column("planting_date", sa.Date(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    # PostGIS geometry column for field polygons (EPSG:4326)
    op.execute("SELECT AddGeometryColumn('fields', 'geometry', 4326, 'POLYGON', 2)")
    op.execute("CREATE INDEX idx_fields_geometry ON fields USING GIST(geometry)")

    op.create_table(
        "satellite_observations",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("field_id", sa.UUID(), sa.ForeignKey("fields.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("ndvi_mean", sa.Float(), nullable=True),
        sa.Column("ndvi_std", sa.Float(), nullable=True),
        sa.Column("ndwi_mean", sa.Float(), nullable=True),
        sa.Column("cloud_cover_pct", sa.Float(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_satellite_field_date", "satellite_observations", ["field_id", "date"])

    op.create_table(
        "weather_snapshots",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("field_id", sa.UUID(), sa.ForeignKey("fields.id"), nullable=False),
        sa.Column("date", sa.Date(), nullable=False),
        sa.Column("temp_max", sa.Float(), nullable=True),
        sa.Column("temp_min", sa.Float(), nullable=True),
        sa.Column("rainfall_mm", sa.Float(), nullable=True),
        sa.Column("eto_mm", sa.Float(), nullable=True),
        sa.Column("forecast_json", sa.JSON(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_index("idx_weather_field_date", "weather_snapshots", ["field_id", "date"])

    op.create_table(
        "yield_predictions",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("field_id", sa.UUID(), sa.ForeignKey("fields.id"), nullable=False),
        sa.Column("predicted_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("predicted_yield_t_ha", sa.Float(), nullable=True),
        sa.Column("confidence_low", sa.Float(), nullable=True),
        sa.Column("confidence_high", sa.Float(), nullable=True),
        sa.Column("features_json", sa.JSON(), nullable=True),
    )

    op.create_table(
        "prescriptions",
        sa.Column("id", sa.UUID(), primary_key=True),
        sa.Column("field_id", sa.UUID(), sa.ForeignKey("fields.id"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("content_md", sa.Text(), nullable=False),
        sa.Column("model_used", sa.String(100), nullable=False, server_default="claude-sonnet-4-6"),
        sa.Column("prompt_tokens", sa.Integer(), nullable=True),
        sa.Column("completion_tokens", sa.Integer(), nullable=True),
    )


def downgrade() -> None:
    op.drop_table("prescriptions")
    op.drop_table("yield_predictions")
    op.drop_table("weather_snapshots")
    op.drop_table("satellite_observations")
    op.execute("SELECT DropGeometryColumn('fields', 'geometry')")
    op.drop_table("fields")
    op.drop_table("farms")
    op.drop_table("users")
    op.drop_table("organizations")
