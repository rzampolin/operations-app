from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from contextvars import ContextVar

import structlog
from sqlalchemy import event
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy import orm as orm_util
from sqlalchemy.orm import Session

from app.config import settings
from app.models.base import TenantBase

logger = structlog.get_logger()

# Context variable holding the current tenant's account_id.
# Set by the request middleware; read by the tenant isolation guard.
_current_account_id: ContextVar[uuid.UUID | None] = ContextVar("current_account_id", default=None)

# Escape hatch for CLI/migration scripts that legitimately need to insert
# tenant-scoped data outside a request context.  Grep for this name to audit
# every call site.  Default is False (fail-closed).
_unsafe_no_tenant_check: ContextVar[bool] = ContextVar("_unsafe_no_tenant_check", default=False)


def set_current_account_id(account_id: uuid.UUID | None) -> None:
    _current_account_id.set(account_id)


def get_current_account_id() -> uuid.UUID | None:
    return _current_account_id.get()


def bypass_tenant_guard(enabled: bool = True) -> None:
    """Explicitly disable the tenant context requirement.

    Usage (admin CLI, seed scripts):
        bypass_tenant_guard()
        try:
            ... insert tenant-scoped rows ...
        finally:
            bypass_tenant_guard(False)

    Every call site is grep-able via ``_unsafe_no_tenant_check``.
    """
    _unsafe_no_tenant_check.set(enabled)


# Async engine
engine = create_async_engine(
    settings.database_url,
    echo=settings.debug,
    pool_size=10,
    max_overflow=20,
    pool_pre_ping=True,
)

async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields a tenant-scoped database session."""
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


# ---------------------------------------------------------------------------
# Tenant isolation guard — READ side
# ---------------------------------------------------------------------------
# Uses do_orm_execute to automatically inject a WHERE account_id = :ctx
# filter on every ORM SELECT against a TenantBase subclass.  Fail-closed:
# if no tenant context is set and bypass is not enabled, the query is
# rejected outright.
#
# IMPORTANT: this guard only fires on ORM queries (select(Model), session.get,
# relationship loads).  Raw SQL via text() or connection.execute() bypasses it
# entirely.  All application queries MUST use the ORM.  Raw SQL is acceptable
# only in migrations and one-off admin scripts — never in request handlers.
# ---------------------------------------------------------------------------


@event.listens_for(Session, "do_orm_execute")
def _enforce_tenant_filter(execute_state):  # type: ignore[no-untyped-def]
    """Automatically filter all TenantBase SELECTs by account_id.

    Fires on the sync Session that backs both sync and async sessions.
    """
    if not execute_state.is_select:
        return

    # Identify whether the query targets a TenantBase subclass
    mapper = getattr(execute_state, "bind_mapper", None)
    if mapper is None:
        return

    entity_class = mapper.class_
    if not issubclass(entity_class, TenantBase):
        return

    bypassed = _unsafe_no_tenant_check.get()
    ctx_account_id = get_current_account_id()

    if ctx_account_id is None and not bypassed:
        raise ValueError(
            f"Tenant isolation violation: SELECT on {entity_class.__name__} "
            f"without tenant context (call set_current_account_id() or "
            f"bypass_tenant_guard() for CLI scripts)"
        )

    # When bypassed with no context, allow unfiltered reads (admin CLI listing
    # all accounts' data).  When context is set, inject the filter.
    if ctx_account_id is not None:
        execute_state.statement = execute_state.statement.options(
            orm_util.with_loader_criteria(
                TenantBase,
                lambda cls: cls.account_id == ctx_account_id,
                include_aliases=True,
            )
        )


# ---------------------------------------------------------------------------
# Tenant isolation guard — WRITE side
# ---------------------------------------------------------------------------


@event.listens_for(Session, "before_flush")
def _enforce_tenant_on_insert(session, flush_context, instances):  # type: ignore[no-untyped-def]
    """Ensure every new TenantBase object has a valid account_id before flush.

    Fail-closed: if no tenant context is set AND the bypass flag is not
    enabled, the insert is rejected.  This prevents silent data leaks when
    middleware forgets to call set_current_account_id().
    """
    for obj in session.new:
        if isinstance(obj, TenantBase):
            if obj.account_id is None:
                raise ValueError(
                    f"Tenant isolation violation: {type(obj).__name__} inserted without account_id"
                )

            bypassed = _unsafe_no_tenant_check.get()
            ctx_account_id = get_current_account_id()

            if ctx_account_id is None and not bypassed:
                raise ValueError(
                    f"Tenant isolation violation: {type(obj).__name__} inserted "
                    f"without tenant context (call set_current_account_id() or "
                    f"bypass_tenant_guard() for CLI scripts)"
                )

            if ctx_account_id is not None and obj.account_id != ctx_account_id:
                raise ValueError(
                    f"Tenant isolation violation: {type(obj).__name__} account_id "
                    f"{obj.account_id} does not match current context {ctx_account_id}"
                )


async def check_db_connection() -> bool:
    """Health check — can we reach the database?"""
    try:
        async with engine.connect() as conn:
            await conn.execute(
                __import__("sqlalchemy").text("SELECT 1")
            )
        return True
    except Exception:
        logger.error("database_health_check_failed", exc_info=True)
        return False
