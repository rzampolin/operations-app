"""Tenant isolation guard tests — both read and write side.

Write side (before_flush):
1. Rejects inserts with account_id=None
2. Rejects inserts where account_id doesn't match context
3. Rejects inserts with no context set (fail-closed)
4. Allows inserts when context matches
5. bypass_tenant_guard() is the explicit escape hatch

Read side (do_orm_execute):
6. SELECTs without context are rejected (fail-closed)
7. SELECTs with context only return rows matching that account_id
8. Account A cannot see Account B's data
9. bypass_tenant_guard() allows unfiltered reads

Uses a sync SQLite engine — both event listeners fire on the sync Session
that backs both sync and async sessions, so SQLite is a valid test target.
No running Postgres required.
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import create_engine, select, text
from sqlalchemy.orm import Session

# Import db module to register the event listeners
import app.db  # noqa: F401
from app.db import bypass_tenant_guard, set_current_account_id
from app.models import Account, Customer
from app.models.base import Base, TenantBase


@pytest.fixture
def sync_session():
    """Yield a sync SQLite session with all tables created."""
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    with Session(engine) as session:
        yield session
    engine.dispose()


@pytest.fixture
def two_accounts(sync_session: Session) -> tuple[Account, Account]:
    """Create two Accounts and flush them."""
    acct_a = Account(id=uuid.uuid4(), business_name="FriendCorp")
    acct_b = Account(id=uuid.uuid4(), business_name="RivalInc")
    sync_session.add_all([acct_a, acct_b])
    sync_session.flush()
    return acct_a, acct_b


@pytest.fixture
def seeded_customers(
    sync_session: Session, two_accounts: tuple[Account, Account]
) -> tuple[Account, Account]:
    """Insert customers for both accounts using bypass, for read-side tests."""
    acct_a, acct_b = two_accounts
    bypass_tenant_guard(True)
    try:
        sync_session.add_all([
            Customer(account_id=acct_a.id, name="Alice Client", email="alice@a.com"),
            Customer(account_id=acct_a.id, name="Bob Client", email="bob@a.com"),
            Customer(account_id=acct_b.id, name="Charlie Client", email="charlie@b.com"),
        ])
        sync_session.flush()
    finally:
        bypass_tenant_guard(False)
    return acct_a, acct_b


# ---------------------------------------------------------------------------
# WRITE-SIDE TESTS (before_flush)
# ---------------------------------------------------------------------------


class TestWriteGuardRejectsNullAccountId:
    def test_insert_without_account_id_raises(
        self, sync_session: Session, two_accounts: tuple[Account, Account]
    ) -> None:
        acct_a, _ = two_accounts
        customer = Customer(
            account_id=acct_a.id,
            name="Ghost",
            email="ghost@example.com",
        )
        from sqlalchemy import inspect as sa_inspect

        sa_inspect(customer).attrs.account_id.history
        customer.account_id = None  # type: ignore[assignment]

        sync_session.add(customer)
        with pytest.raises(ValueError, match="inserted without account_id"):
            sync_session.flush()


class TestWriteGuardRejectsMismatchedContext:
    def test_insert_with_wrong_account_id_raises(
        self,
        sync_session: Session,
        two_accounts: tuple[Account, Account],
    ) -> None:
        acct_a, acct_b = two_accounts
        set_current_account_id(acct_a.id)
        try:
            customer = Customer(
                account_id=acct_b.id,
                name="Misrouted",
                email="wrong@example.com",
            )
            sync_session.add(customer)
            with pytest.raises(ValueError, match="does not match current context"):
                sync_session.flush()
        finally:
            set_current_account_id(None)


class TestWriteGuardRejectsNoContext:
    def test_insert_with_no_context_raises(
        self,
        sync_session: Session,
        two_accounts: tuple[Account, Account],
    ) -> None:
        """Fail-closed: no context set and no bypass = reject."""
        acct_a, _ = two_accounts
        set_current_account_id(None)
        bypass_tenant_guard(False)
        customer = Customer(
            account_id=acct_a.id,
            name="Orphan Customer",
            email="orphan@example.com",
        )
        sync_session.add(customer)
        with pytest.raises(ValueError, match="without tenant context"):
            sync_session.flush()


class TestWriteGuardAllowsValidInserts:
    def test_insert_with_matching_context_succeeds(
        self,
        sync_session: Session,
        two_accounts: tuple[Account, Account],
    ) -> None:
        acct_a, _ = two_accounts
        set_current_account_id(acct_a.id)
        try:
            customer = Customer(
                account_id=acct_a.id,
                name="Good Customer",
                email="good@example.com",
            )
            sync_session.add(customer)
            sync_session.flush()
            assert customer.id is not None
            assert customer.account_id == acct_a.id
        finally:
            set_current_account_id(None)


class TestWriteBypassFlag:
    def test_bypass_allows_insert_without_context(
        self,
        sync_session: Session,
        two_accounts: tuple[Account, Account],
    ) -> None:
        acct_a, _ = two_accounts
        set_current_account_id(None)
        bypass_tenant_guard(True)
        try:
            customer = Customer(
                account_id=acct_a.id,
                name="CLI Customer",
                email="cli@example.com",
            )
            sync_session.add(customer)
            sync_session.flush()
            assert customer.id is not None
        finally:
            bypass_tenant_guard(False)

    def test_bypass_still_rejects_null_account_id(
        self,
        sync_session: Session,
        two_accounts: tuple[Account, Account],
    ) -> None:
        set_current_account_id(None)
        bypass_tenant_guard(True)
        try:
            customer = Customer(
                account_id=two_accounts[0].id,
                name="Still Needs ID",
                email="needs@example.com",
            )
            from sqlalchemy import inspect as sa_inspect

            sa_inspect(customer).attrs.account_id.history
            customer.account_id = None  # type: ignore[assignment]
            sync_session.add(customer)
            with pytest.raises(ValueError, match="inserted without account_id"):
                sync_session.flush()
        finally:
            bypass_tenant_guard(False)


# ---------------------------------------------------------------------------
# READ-SIDE TESTS (do_orm_execute)
# ---------------------------------------------------------------------------


class TestReadGuardRejectsNoContext:
    def test_select_without_context_raises(
        self,
        sync_session: Session,
        seeded_customers: tuple[Account, Account],
    ) -> None:
        """Fail-closed: SELECT on TenantBase with no context = reject."""
        set_current_account_id(None)
        bypass_tenant_guard(False)
        with pytest.raises(ValueError, match="SELECT on Customer without tenant context"):
            sync_session.execute(select(Customer))


class TestReadGuardFiltersbyAccount:
    def test_account_a_only_sees_own_customers(
        self,
        sync_session: Session,
        seeded_customers: tuple[Account, Account],
    ) -> None:
        acct_a, _ = seeded_customers
        set_current_account_id(acct_a.id)
        try:
            rows = sync_session.execute(select(Customer)).scalars().all()
            assert len(rows) == 2
            assert all(c.account_id == acct_a.id for c in rows)
            names = {c.name for c in rows}
            assert names == {"Alice Client", "Bob Client"}
        finally:
            set_current_account_id(None)

    def test_account_b_only_sees_own_customers(
        self,
        sync_session: Session,
        seeded_customers: tuple[Account, Account],
    ) -> None:
        _, acct_b = seeded_customers
        set_current_account_id(acct_b.id)
        try:
            rows = sync_session.execute(select(Customer)).scalars().all()
            assert len(rows) == 1
            assert rows[0].account_id == acct_b.id
            assert rows[0].name == "Charlie Client"
        finally:
            set_current_account_id(None)

    def test_cross_tenant_data_invisible(
        self,
        sync_session: Session,
        seeded_customers: tuple[Account, Account],
    ) -> None:
        """Account A cannot see Account B's customers, and vice versa."""
        acct_a, acct_b = seeded_customers

        set_current_account_id(acct_a.id)
        try:
            a_rows = sync_session.execute(select(Customer)).scalars().all()
            a_ids = {c.id for c in a_rows}
        finally:
            set_current_account_id(None)

        set_current_account_id(acct_b.id)
        try:
            b_rows = sync_session.execute(select(Customer)).scalars().all()
            b_ids = {c.id for c in b_rows}
        finally:
            set_current_account_id(None)

        assert a_ids.isdisjoint(b_ids), "Tenant A and B share customer IDs"


class TestReadBypassFlag:
    def test_bypass_allows_unfiltered_read(
        self,
        sync_session: Session,
        seeded_customers: tuple[Account, Account],
    ) -> None:
        """With bypass, all rows across all accounts are visible."""
        set_current_account_id(None)
        bypass_tenant_guard(True)
        try:
            rows = sync_session.execute(select(Customer)).scalars().all()
            assert len(rows) == 3
        finally:
            bypass_tenant_guard(False)


# ---------------------------------------------------------------------------
# RELATIONSHIP / LAZY-LOAD ENFORCEMENT
# ---------------------------------------------------------------------------


class TestReadGuardAppliesToRelationships:
    def test_lazy_load_filters_by_tenant(
        self,
        sync_session: Session,
        two_accounts: tuple[Account, Account],
    ) -> None:
        """Loader criteria must propagate to lazy-loaded relationships.

        Scenario: Account A owns a Project with one legitimate TimeEntry.
        A rogue TimeEntry belonging to Account B is manually inserted
        against the same project_id (simulating a corrupt FK — the exact
        case where lazy loading leaks in multi-tenant apps).

        When Account A accesses project.time_entries, only A's entry
        should be visible; B's rogue entry must be filtered out.
        """
        from datetime import date

        from app.models import Customer, Project, TimeEntry

        acct_a, acct_b = two_accounts

        # Seed data under bypass
        bypass_tenant_guard(True)
        try:
            cust = Customer(
                account_id=acct_a.id,
                name="Tenant A Client",
                email="client@a.com",
            )
            sync_session.add(cust)
            sync_session.flush()

            project = Project(
                account_id=acct_a.id,
                customer_id=cust.id,
                name="A's Project",
            )
            sync_session.add(project)
            sync_session.flush()

            # Legitimate time entry — Account A's
            entry_a = TimeEntry(
                account_id=acct_a.id,
                project_id=project.id,
                description="Legit work",
                date=date(2026, 1, 15),
                hours="2.0",
            )
            # Rogue time entry — Account B's, but pointing at A's project
            entry_b = TimeEntry(
                account_id=acct_b.id,
                project_id=project.id,
                description="Rogue entry from B",
                date=date(2026, 1, 15),
                hours="99.0",
            )
            sync_session.add_all([entry_a, entry_b])
            sync_session.flush()

            # Sanity check: two time_entries exist in the DB
            raw_count = sync_session.execute(
                text("SELECT count(*) FROM time_entries")
            ).scalar()
            assert raw_count == 2
        finally:
            bypass_tenant_guard(False)

        # Now query as Account A and lazy-load the relationship
        set_current_account_id(acct_a.id)
        try:
            # Expire to force a fresh lazy load from the DB
            sync_session.expire(project, ["time_entries"])
            entries = project.time_entries

            assert len(entries) == 1, (
                f"Expected 1 entry for Account A, got {len(entries)} — "
                f"loader criteria did not filter the relationship"
            )
            assert entries[0].account_id == acct_a.id
            assert entries[0].description == "Legit work"
        finally:
            set_current_account_id(None)


# ---------------------------------------------------------------------------
# RAW SQL BOUNDARY
# ---------------------------------------------------------------------------


class TestRawSqlBypassesGuard:
    def test_text_query_is_not_intercepted(
        self,
        sync_session: Session,
        seeded_customers: tuple[Account, Account],
    ) -> None:
        """Raw text() SQL bypasses the tenant guard entirely.

        This is by design — do_orm_execute only fires on ORM-level queries.
        All application code MUST use ORM queries (select(Model), session.get,
        relationship loads).  Raw SQL is acceptable only in Alembic migrations
        and one-off admin scripts — never in request handlers.

        This test exists so future developers know the rule and don't
        accidentally assume text() is safe.
        """
        set_current_account_id(None)
        bypass_tenant_guard(False)
        # ORM query would raise here — raw SQL does not
        rows = sync_session.execute(text("SELECT * FROM customers")).fetchall()
        assert len(rows) == 3, "Raw SQL sees all rows, unfiltered"


# ---------------------------------------------------------------------------
# MODEL COVERAGE
# ---------------------------------------------------------------------------


class TestAllModelsAreTenantScoped:
    def test_every_tenant_model_inherits_tenant_base(self) -> None:
        from app.models import (
            Appointment,
            AuditLog,
            Customer,
            Invoice,
            LineItem,
            MessageLog,
            Project,
            TeamMember,
            TimeEntry,
        )

        tenant_models = [
            TeamMember, Customer, Project, TimeEntry,
            Invoice, LineItem, Appointment, MessageLog, AuditLog,
        ]
        for model in tenant_models:
            assert issubclass(model, TenantBase), (
                f"{model.__name__} must inherit TenantBase"
            )
            col_names = [c.name for c in model.__table__.columns]
            assert "account_id" in col_names, (
                f"{model.__name__} missing account_id column"
            )

    def test_account_is_not_tenant_scoped(self) -> None:
        """Account is the tenant boundary itself — not a TenantBase."""
        assert not issubclass(Account, TenantBase)
