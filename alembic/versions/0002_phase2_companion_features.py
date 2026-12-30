"""Add Phase 2 companion settings and dialogue_history table.

Revision ID: 0002_phase2_companion_features
Revises: 0001_initial_schema
Create Date: 2026-12-30
"""

from __future__ import annotations

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = "0002_phase2_companion_features"
down_revision: Union[str, None] = "0001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    with op.batch_alter_table("app_settings") as batch_op:
        batch_op.add_column(
            sa.Column("movement_enabled", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(
            sa.Column("animation_enabled", sa.Boolean(), nullable=False, server_default=sa.true())
        )
        batch_op.add_column(
            sa.Column("reduced_motion", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(
            sa.Column(
                "personality_mode",
                sa.String(length=32),
                nullable=False,
                server_default="best_friend",
            )
        )
        batch_op.add_column(
            sa.Column(
                "preferred_language",
                sa.String(length=24),
                nullable=False,
                server_default="mixed",
            )
        )
        batch_op.add_column(
            sa.Column(
                "bubble_duration_seconds",
                sa.Integer(),
                nullable=False,
                server_default="10",
            )
        )
        batch_op.add_column(
            sa.Column("silent_mode", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(
            sa.Column("voice_enabled", sa.Boolean(), nullable=False, server_default=sa.false())
        )
        batch_op.add_column(
            sa.Column("voice_name", sa.String(length=120), nullable=True)
        )
        batch_op.add_column(
            sa.Column("voice_volume", sa.Float(), nullable=False, server_default="0.7")
        )
        batch_op.add_column(
            sa.Column("voice_rate", sa.Float(), nullable=False, server_default="0.0")
        )

    op.create_table(
        "dialogue_history",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("message_key", sa.String(length=120), nullable=False),
        sa.Column("language", sa.String(length=24), nullable=False),
        sa.Column("personality", sa.String(length=32), nullable=False),
        sa.Column("emotion", sa.String(length=32), nullable=False),
        sa.Column("shown_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )


def downgrade() -> None:
    op.drop_table("dialogue_history")
    with op.batch_alter_table("app_settings") as batch_op:
        batch_op.drop_column("voice_rate")
        batch_op.drop_column("voice_volume")
        batch_op.drop_column("voice_name")
        batch_op.drop_column("voice_enabled")
        batch_op.drop_column("silent_mode")
        batch_op.drop_column("bubble_duration_seconds")
        batch_op.drop_column("preferred_language")
        batch_op.drop_column("personality_mode")
        batch_op.drop_column("reduced_motion")
        batch_op.drop_column("animation_enabled")
        batch_op.drop_column("movement_enabled")
