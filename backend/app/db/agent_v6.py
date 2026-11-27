import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME

TABLES = ("agent_runs", "agent_steps")


def columns(name):
    fields = [sa.Column("id", sa.Integer, primary_key=True)]
    if name == "agent_steps":
        return fields + [
            sa.Column("run_id", sa.Integer, sa.ForeignKey("agent_runs.id"), nullable=False),
            sa.Column("ordinal", sa.Integer, nullable=False),
            sa.Column("tool", sa.String(40), nullable=False),
            sa.Column("state", sa.String(20), nullable=False),
            sa.Column("elapsed_ms", sa.Integer),
            sa.Column("summary", sa.JSON),
            sa.UniqueConstraint("run_id", "ordinal"),
        ]
    return fields + [
        sa.Column("actor_id", sa.Integer, nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("started_at", DATETIME(fsp=6), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("task_id", sa.Integer),
        sa.Column("error", sa.String(100)),
        sa.UniqueConstraint("actor_id", "request_id"),
    ]
