import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME

TABLES = ("agent_proposals", "agent_proposal_events")


def columns(name):
    fields = [sa.Column("id", sa.Integer, primary_key=True)]
    if name == "agent_proposal_events":
        return fields + [
            sa.Column("proposal_id", sa.Integer, sa.ForeignKey("agent_proposals.id"), nullable=False),
            sa.Column("state", sa.String(20), nullable=False),
            sa.Column("occurred_at", DATETIME(fsp=6), nullable=False),
        ]
    return fields + [
        sa.Column("actor_id", sa.Integer, nullable=False),
        sa.Column("organization_id", sa.Integer, nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("intent", sa.JSON, nullable=False),
        sa.Column("preview", sa.JSON, nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("expires_at", DATETIME(fsp=6), nullable=False),
        sa.Column("state", sa.String(20), nullable=False),
        sa.Column("result_id", sa.Integer),
        sa.UniqueConstraint("actor_id", "organization_id", "request_id"),
    ]
