"""Frozen schema for revision 0005."""
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME

TABLES = ("task_documents", "rag_requests")


def columns(name):
    def reference(field, target):
        return sa.Column(field, sa.Integer, sa.ForeignKey(target, ondelete="CASCADE"), nullable=False)

    fields = [sa.Column("id", sa.Integer, primary_key=True)]
    if name == "task_documents":
        return fields + [reference("task_id", "tasks.id"), reference("document_id", "knowledge_documents.id"),
                         sa.UniqueConstraint("task_id", "document_id")]
    return fields + [
        reference("actor_id", "user_accounts.id"),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("started_at", DATETIME(fsp=6), nullable=False),
        sa.Column("state", sa.String(16), nullable=False),
        sa.Column("embedding_model", sa.String(200), nullable=False),
        sa.Column("answer_model", sa.String(200), nullable=False),
        sa.Column("elapsed_ms", sa.Integer), sa.Column("usage", sa.JSON),
        sa.Column("error_code", sa.String(32)), sa.Column("spans", sa.JSON),
        sa.UniqueConstraint("actor_id", "request_id"),
    ]
