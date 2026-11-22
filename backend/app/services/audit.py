from contextlib import contextmanager
from dataclasses import dataclass
import logging

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import AuditLog
from app.schemas.identity import AuditRead
from app.services.authorization import Actor, require
from app.services.exceptions import PermissionDeniedError

logger = logging.getLogger(__name__)


@dataclass
class Operation:
    resource_id: int | None


def add_audit(session, actor, action, resource, resource_id, result):
    session.add(AuditLog(
        organization_id=actor.organization_id if actor else None,
        actor_id=actor.id if actor else None,
        action=action, resource=resource, resource_id=resource_id, result=result,
    ))


def record_failure(session, actor, action, resource, resource_id, result):
    try:
        with session.begin():
            add_audit(session, actor, action, resource, resource_id, result)
    except SQLAlchemyError:
        # Availability failures can also prevent the failure record from reaching the DB.
        logger.warning("Audit write unavailable for action %s", action)


@contextmanager
def mutation(session: Session, actor: Actor, action: str, resource: str, resource_id=None):
    """Keep success in the same transaction as the business write."""
    operation = Operation(resource_id)
    transaction = session.get_transaction() or session.begin()
    try:
        with transaction:
            yield operation
            add_audit(session, actor, action, resource, operation.resource_id, "success")
    except Exception as error:
        result = "denied" if isinstance(error, PermissionDeniedError) else "failed"
        try:
            session.rollback()
        except SQLAlchemyError:
            logger.warning("Rollback unavailable for action %s", action)
        else:
            # Use the original target ID only; rolled-back creates have no persisted ID.
            record_failure(session, actor, action, resource, resource_id, result)
        raise


def list_audit(session, actor, page):
    require(actor, "audit:read")
    rows = session.scalars(
        select(AuditLog).where(AuditLog.organization_id == actor.organization_id)
        .order_by(AuditLog.id.desc()).offset(page.offset).limit(page.limit)
    ).all()
    return [AuditRead.model_validate(row) for row in rows]
