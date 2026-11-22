"""Frozen definitions used by revision 0004 and the initial document mappings."""
import sqlalchemy as sa
from sqlalchemy.dialects.mysql import DATETIME, MEDIUMBLOB

TABLES = ("knowledge_documents", "document_versions", "document_chunks", "document_vectors")


def columns(name):
    c = sa.Column
    integer = sa.Integer
    string = sa.String
    def fk(key, target, **options):
        return c(key, integer, sa.ForeignKey(target, **options), nullable=False)

    fields = {
        TABLES[0]: [
            fk("organization_id", "organizations.id"), fk("owner_id", "user_accounts.id"),
            c("department_id", integer, sa.ForeignKey("departments.id")), c("scope", string(16), nullable=False),
            c("name", string(200), nullable=False), c("active_number", integer), c("latest_number", integer, nullable=False),
        ],
        TABLES[1]: [
            fk("document_id", "knowledge_documents.id", ondelete="CASCADE"), fk("uploader_id", "user_accounts.id"),
            c("number", integer, nullable=False), c("filename", string(200), nullable=False),
            c("original", MEDIUMBLOB, nullable=False), c("checksum", string(64), nullable=False),
            c("size", integer, nullable=False), c("state", string(16), nullable=False), c("error", string(200)),
            c("lease", string(32)), c("expires", DATETIME(fsp=6)), c("progress", integer, nullable=False),
            c("created_at", DATETIME(fsp=6), nullable=False), sa.UniqueConstraint("document_id", "number"),
        ],
        TABLES[2]: [
            fk("version_id", "document_versions.id", ondelete="CASCADE"), c("ordinal", integer, nullable=False),
            c("body", sa.Text, nullable=False), c("line_start", integer, nullable=False), c("line_end", integer, nullable=False),
            c("section", sa.Text, nullable=False), sa.UniqueConstraint("version_id", "ordinal"),
        ],
        TABLES[3]: [
            fk("chunk_id", "document_chunks.id", ondelete="CASCADE"), c("model", string(200), nullable=False),
            c("dimension", integer, nullable=False), c("embedding", sa.JSON, nullable=False), sa.UniqueConstraint("chunk_id"),
        ],
    }
    return [c("id", integer, primary_key=True), *fields[name]]
