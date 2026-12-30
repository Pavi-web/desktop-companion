"""Initial schema for MayaKannan Phase 1.

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-30
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0001_initial_schema"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "app_settings",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_display_name", sa.String(length=80), nullable=False),
        sa.Column("user_full_name", sa.String(length=120), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("weekday_activation_time", sa.String(length=5), nullable=False),
        sa.Column("weekend_activation_time", sa.String(length=5), nullable=False),
        sa.Column("auto_startup_enabled", sa.Boolean(), nullable=False),
        sa.Column("offline_fallback_enabled", sa.Boolean(), nullable=False),
        sa.Column("offline_fallback_delay_seconds", sa.Integer(), nullable=False),
        sa.Column("character_visible", sa.Boolean(), nullable=False),
        sa.Column("character_always_on_top", sa.Boolean(), nullable=False),
        sa.Column("character_scale", sa.Float(), nullable=False),
        sa.Column("character_pos_x", sa.Integer(), nullable=True),
        sa.Column("character_pos_y", sa.Integer(), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "activation_state",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("last_welcome_date", sa.String(length=10), nullable=True),
        sa.Column("last_activation_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_activation_reason", sa.String(length=40), nullable=True),
        sa.Column("last_connectivity_state", sa.Boolean(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )

    op.create_table(
        "activation_logs",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("occurred_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("local_date", sa.String(length=10), nullable=False),
        sa.Column("reason", sa.String(length=40), nullable=False),
        sa.Column("online", sa.Boolean(), nullable=False),
        sa.Column("welcome_shown", sa.Boolean(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("activation_logs")
    op.drop_table("activation_state")
    op.drop_table("app_settings")
