from datetime import timedelta, timezone

from sqlalchemy import delete, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.security import (
    DUMMY_PASSWORD_HASH, csrf_token, hash_password, make_session_token, token_digest, utc_now, verify_password,
)
from app.models import Employee, LoginSession, Organization, UserAccount
from app.schemas.identity import AccountCreate, AccountRead, AccountUpdate, CurrentUser, LoginInput
from app.services.audit import add_audit, mutation, record_failure
from app.services.authorization import Actor, require
from app.services.exceptions import AccountConflictError, AccountNotFoundError, AuthenticationError, EmployeeReferenceError


def lock_organization(session: Session, organization_id: int):
    # Serialize membership, session revocation and mutations within one organization.
    return session.scalar(select(Organization).where(Organization.id == organization_id).with_for_update())


def _identity_query():
    return (
        select(UserAccount, Organization.name, Employee.department_id)
        .join(Organization, Organization.id == UserAccount.organization_id)
        .outerjoin(Employee, (Employee.id == UserAccount.employee_id)
                   & (Employee.organization_id == UserAccount.organization_id))
    )


def _actor(account, department_id):
    return Actor(account.id, account.organization_id, account.role, account.employee_id, department_id)


def _current_user(account, organization_name, department_id, expires_at, token):
    return CurrentUser(
        **AccountRead.model_validate(account).model_dump(),
        organization_id=account.organization_id, organization_name=organization_name,
        department_id=department_id, expires_at=expires_at.replace(tzinfo=timezone.utc),
        csrf_token=csrf_token(token), permissions=list(_actor(account, department_id).permissions),
    )


def authenticate(session: Session, token: str | None, *, lock: bool = False):
    hashed_token = token_digest(token)
    if hashed_token is None:
        raise AuthenticationError("请先登录")
    conditions = (
        LoginSession.token_digest == hashed_token, LoginSession.expires_at > utc_now(),
        UserAccount.active.is_(True),
        or_(UserAccount.role == "org_admin", Employee.id.is_not(None)),
    )
    query = (
        _identity_query().add_columns(LoginSession.expires_at)
        .join(LoginSession, LoginSession.user_id == UserAccount.id).where(*conditions)
    )
    if lock:
        organization_id = session.scalar(
            select(UserAccount.organization_id).join(LoginSession, LoginSession.user_id == UserAccount.id)
            .where(LoginSession.token_digest == hashed_token)
        )
        # Start a fresh snapshot after finding the organization, before taking its lock.
        session.rollback()
        if organization_id is None or lock_organization(session, organization_id) is None:
            raise AuthenticationError("登录已失效，请重新登录")
        # A locking read sees revocations committed while this request was waiting.
        query = query.with_for_update()
    row = session.execute(query).one_or_none()
    if row is None:
        raise AuthenticationError("登录已失效，请重新登录")
    account, organization_name, department_id, expires_at = row
    if expires_at <= utc_now():
        raise AuthenticationError("登录已失效，请重新登录")
    return _actor(account, department_id), _current_user(account, organization_name, department_id, expires_at, token)


def login(session: Session, payload: LoginInput, ttl_seconds: int, old_token: str | None):
    try:
        with session.begin():
            organization_id = session.scalar(
                select(UserAccount.organization_id).where(UserAccount.username == payload.username)
            )
            if organization_id is not None:
                lock_organization(session, organization_id)
            row = session.execute(
                _identity_query().where(UserAccount.username == payload.username).with_for_update()
            ).one_or_none() if organization_id is not None else None
            password_hash = row[0].password_hash if row else DUMMY_PASSWORD_HASH
            correct = verify_password(payload.password.get_secret_value(), password_hash)
            if not row or not correct:
                raise AuthenticationError("用户名或密码错误，或账号不可用")
            account, organization_name, department_id = row
            if not account.active or (account.role != "org_admin" and department_id is None):
                raise AuthenticationError("用户名或密码错误，或账号不可用")
            token = make_session_token()
            now = utc_now()
            expires_at = now + timedelta(seconds=ttl_seconds)
            session.execute(delete(LoginSession).where(
                LoginSession.user_id == account.id,
                or_(LoginSession.expires_at <= now, LoginSession.token_digest == token_digest(old_token)),
            ))
            session.add(LoginSession(user_id=account.id, token_digest=token_digest(token), expires_at=expires_at))
            add_audit(session, _actor(account, department_id), "login", "account", account.id, "success")
            current = _current_user(account, organization_name, department_id, expires_at, token)
        return current, token
    except AuthenticationError:
        record_failure(session, None, "login", "account", None, "denied")
        raise


def logout(session, actor, token):
    with mutation(session, actor, "logout", "account", actor.id):
        session.execute(delete(LoginSession).where(LoginSession.token_digest == token_digest(token)))


def list_accounts(session, actor, page):
    require(actor, "accounts:manage")
    rows = session.scalars(select(UserAccount).where(UserAccount.organization_id == actor.organization_id)
                           .order_by(UserAccount.id).offset(page.offset).limit(page.limit)).all()
    return [AccountRead.model_validate(account) for account in rows]


def _validate_binding(session, organization_id, employee_id):
    if employee_id is None:
        return
    if session.scalar(select(Employee.id).where(
        Employee.organization_id == organization_id, Employee.id == employee_id
    )) is None:
        raise EmployeeReferenceError("绑定员工不存在")


def create_account(session: Session, actor: Actor, payload: AccountCreate) -> AccountRead:
    try:
        with mutation(session, actor, "create", "account") as operation:
            require(actor, "accounts:manage")
            _validate_binding(session, actor.organization_id, payload.employee_id)
            if payload.role != "org_admin" and payload.employee_id is None:
                raise AccountConflictError("普通员工和部门负责人账号必须绑定员工")
            account = UserAccount(
                organization_id=actor.organization_id, employee_id=payload.employee_id,
                username=payload.username, role=payload.role, active=True,
                password_hash=hash_password(payload.password.get_secret_value()),
            )
            session.add(account)
            session.flush()
            result = AccountRead.model_validate(account)
            operation.resource_id = account.id
        return result
    except IntegrityError as error:
        raise AccountConflictError("用户名不可用或员工已绑定账号") from error


def update_account(session: Session, actor: Actor, account_id: int, payload: AccountUpdate) -> AccountRead:
    try:
        with mutation(session, actor, "update", "account", account_id):
            require(actor, "accounts:manage")
            account = session.scalar(select(UserAccount).where(
                UserAccount.organization_id == actor.organization_id, UserAccount.id == account_id,
            ).with_for_update())
            if account is None:
                raise AccountNotFoundError("账号不存在")
            changes = payload.model_dump(exclude_unset=True)
            if "employee_id" in changes:
                _validate_binding(session, actor.organization_id, changes["employee_id"])
                if account.employee_id is not None and changes["employee_id"] is None:
                    changes["active"] = False
            role = changes.get("role", account.role)
            active = changes.get("active", account.active)
            if role != "org_admin" and active and changes.get("employee_id", account.employee_id) is None:
                raise AccountConflictError("启用该账号前必须绑定员工")
            if account.active and account.role == "org_admin" and (not active or role != "org_admin"):
                another_admin = session.scalar(select(UserAccount.id).where(
                    UserAccount.organization_id == actor.organization_id,
                    UserAccount.id != account.id, UserAccount.role == "org_admin", UserAccount.active.is_(True),
                ).limit(1).with_for_update())
                if another_admin is None:
                    raise AccountConflictError("必须保留至少一个有效组织管理员")
            changed = any(getattr(account, field) != value for field, value in changes.items())
            for field, value in changes.items():
                setattr(account, field, value)
            if changed:
                session.execute(delete(LoginSession).where(LoginSession.user_id == account.id))
            session.flush()
            result = AccountRead.model_validate(account)
        return result
    except IntegrityError as error:
        raise AccountConflictError("员工已绑定其他账号或账号数据冲突") from error
