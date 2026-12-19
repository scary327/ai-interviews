"""Version interview plans and store structured answer analysis."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects.postgresql import JSONB

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None

_FOLLOW_UP_CHECK = "evaluations_follow_up_no_check"


def upgrade() -> None:
    op.add_column(
        "interview_plans",
        sa.Column("version", sa.SmallInteger(), server_default=sa.text("1"), nullable=False),
        schema="ai",
    )
    op.add_column("evaluations", sa.Column("analysis", JSONB(), nullable=True), schema="ai")
    op.drop_constraint(_FOLLOW_UP_CHECK, "evaluations", schema="ai", type_="check")
    op.create_check_constraint(
        _FOLLOW_UP_CHECK, "evaluations", "follow_up_no BETWEEN 0 AND 2", schema="ai"
    )


def downgrade() -> None:
    op.execute(
        """
        DO $$
        BEGIN
            IF EXISTS (SELECT 1 FROM ai.interview_plans WHERE version <> 1)
               OR EXISTS (
                   SELECT 1 FROM ai.evaluations WHERE follow_up_no > 1 OR analysis IS NOT NULL
               ) THEN
                RAISE EXCEPTION 'Cannot downgrade migration 0004 while adaptive interview data exists';
            END IF;
        END
        $$
        """
    )
    op.drop_constraint(_FOLLOW_UP_CHECK, "evaluations", schema="ai", type_="check")
    op.create_check_constraint(
        _FOLLOW_UP_CHECK, "evaluations", "follow_up_no BETWEEN 0 AND 1", schema="ai"
    )
    op.drop_column("evaluations", "analysis", schema="ai")
    op.drop_column("interview_plans", "version", schema="ai")
