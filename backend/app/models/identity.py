from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, ForeignKey, ForeignKeyConstraint, Index, String, UniqueConstraint, text
from sqlalchemy.dialects.mysql import DATETIME, TINYINT
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

TABLE_OPTIONS = {"mysql_engine": "InnoDB", "mysql_charset": "utf8mb4", "mysql_collate": "utf8mb4_unicode_ci"}
INITIAL_ORGANIZATION_ID = 1
INITIAL_ORGANIZATION_SLUG = "initial"


class Organization(Base):
    __tablename__ = "organizations"
    __table_args__ = TABLE_OPTIONS

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    slug: Mapped[str] = mapped_column(String(64, collation="utf8mb4_bin"), unique=True)
    name: Mapped[str] = mapped_column(String(100))


class UserAccount(Base):
    __tablename__ = "user_accounts"
    __table_args__ = (
        UniqueConstraint("organization_id", "employee_id", name="uq_users_org_employee"),
        ForeignKeyConstraint(
            ["organization_id", "employee_id"], ["employees.organization_id", "employees.id"],
            name="fk_users_org_employee",
        ),
        CheckConstraint("role IN ('employee', 'department_lead', 'org_admin')", name="ck_users_role"),
        CheckConstraint(
            "active = 0 OR role = 'org_admin' OR employee_id IS NOT NULL", name="ck_users_active_binding",
        ),
        TABLE_OPTIONS,
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int] = mapped_column(ForeignKey("organizations.id", name="fk_users_org"))
    employee_id: Mapped[int | None]
    username: Mapped[str] = mapped_column(String(64, collation="utf8mb4_bin"), unique=True)
    password_hash: Mapped[str] = mapped_column(String(255, collation="utf8mb4_bin"))
    role: Mapped[str] = mapped_column(String(20, collation="utf8mb4_bin"))
    active: Mapped[bool] = mapped_column(Boolean().with_variant(TINYINT(display_width=1), "mysql"), server_default=text("1"))


class LoginSession(Base):
    __tablename__ = "login_sessions"
    __table_args__ = TABLE_OPTIONS

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("user_accounts.id", name="fk_sessions_user"), index=True)
    token_digest: Mapped[str] = mapped_column(String(64, collation="utf8mb4_bin"), unique=True)
    expires_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), index=True)


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (Index("ix_audit_org_id", "organization_id", "id"), TABLE_OPTIONS)

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    organization_id: Mapped[int | None] = mapped_column(ForeignKey("organizations.id", name="fk_audit_org"))
    actor_id: Mapped[int | None] = mapped_column(ForeignKey("user_accounts.id", name="fk_audit_actor"), index=True)
    action: Mapped[str] = mapped_column(String(40, collation="utf8mb4_bin"))
    resource: Mapped[str] = mapped_column(String(24, collation="utf8mb4_bin"))
    resource_id: Mapped[int | None]
    result: Mapped[str] = mapped_column(String(24, collation="utf8mb4_bin"))
    created_at: Mapped[datetime] = mapped_column(DATETIME(fsp=6), server_default=text("(UTC_TIMESTAMP(6))"))
