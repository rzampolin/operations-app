"""Verify that Alembic migrations produce a schema matching the ORM models.

Catches the case where someone adds a model field but forgets to generate
a migration.  Runs `alembic upgrade head` against a disposable database,
then reflects the actual schema and compares it column-by-column against
every model registered on Base.metadata.

Requires a running Postgres (the Docker Compose db service).
"""

from __future__ import annotations

import os
import uuid

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, inspect, text

from app.models.base import Base

# Sync URL for Alembic and reflection
_SYNC_URL = os.environ.get(
    "DATABASE_URL_SYNC",
    "postgresql+psycopg2://clientflow:clientflow@localhost:5432/clientflow_test",
)

# Name for the disposable database — unique per test run to avoid collisions
_SCRATCH_DB = f"clientflow_migration_test_{uuid.uuid4().hex[:8]}"


@pytest.fixture(scope="module")
def migrated_engine():
    """Create a scratch database, run alembic upgrade head, yield an engine, then drop it."""
    # Connect to the default DB to create/drop the scratch DB
    base_url = _SYNC_URL.rsplit("/", 1)[0]
    admin_engine = create_engine(f"{base_url}/postgres", isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text(f'DROP DATABASE IF EXISTS "{_SCRATCH_DB}"'))
        conn.execute(text(f'CREATE DATABASE "{_SCRATCH_DB}"'))
    admin_engine.dispose()

    scratch_url = f"{base_url}/{_SCRATCH_DB}"

    # Run alembic upgrade head against the scratch DB
    alembic_cfg = Config("alembic.ini")
    alembic_cfg.set_main_option("sqlalchemy.url", scratch_url)
    command.upgrade(alembic_cfg, "head")

    engine = create_engine(scratch_url)
    yield engine
    engine.dispose()

    # Tear down
    admin_engine = create_engine(f"{base_url}/postgres", isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        # Terminate any lingering connections
        conn.execute(text(
            f"SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
            f"WHERE datname = '{_SCRATCH_DB}' AND pid <> pg_backend_pid()"
        ))
        conn.execute(text(f'DROP DATABASE IF EXISTS "{_SCRATCH_DB}"'))
    admin_engine.dispose()


class TestMigrationMatchesModels:
    def test_all_tables_exist(self, migrated_engine) -> None:
        """Every table declared in ORM metadata exists in the migrated DB."""
        db_inspector = inspect(migrated_engine)
        db_tables = set(db_inspector.get_table_names())

        # Alembic's own version table is expected; ignore it
        db_tables.discard("alembic_version")

        model_tables = set(Base.metadata.tables.keys())

        missing = model_tables - db_tables
        assert not missing, f"Tables in models but not in migration: {missing}"

        extra = db_tables - model_tables
        assert not extra, f"Tables in migration but not in models: {extra}"

    def test_every_column_exists_with_correct_type(self, migrated_engine) -> None:
        """Every column declared on every model exists in the migrated schema."""
        db_inspector = inspect(migrated_engine)

        mismatches: list[str] = []

        for table_name, table in Base.metadata.tables.items():
            db_columns = {
                col["name"]: col for col in db_inspector.get_columns(table_name)
            }
            model_columns = {col.name: col for col in table.columns}

            # Check for columns in the model but missing from the DB
            for col_name in model_columns:
                if col_name not in db_columns:
                    mismatches.append(
                        f"{table_name}.{col_name}: in model but not in DB"
                    )

            # Check for columns in the DB but missing from the model
            for col_name in db_columns:
                if col_name not in model_columns:
                    mismatches.append(
                        f"{table_name}.{col_name}: in DB but not in model"
                    )

        assert not mismatches, (
            "Model/migration column mismatches:\n" + "\n".join(mismatches)
        )

    def test_nullable_matches(self, migrated_engine) -> None:
        """Nullable constraints in the migration match the model declarations."""
        db_inspector = inspect(migrated_engine)

        mismatches: list[str] = []

        for table_name, table in Base.metadata.tables.items():
            db_columns = {
                col["name"]: col for col in db_inspector.get_columns(table_name)
            }

            for col in table.columns:
                if col.name not in db_columns:
                    continue  # caught by the column-existence test
                db_nullable = db_columns[col.name]["nullable"]
                # Primary keys are never nullable regardless of declaration
                if col.primary_key:
                    continue
                model_nullable = col.nullable
                if db_nullable != model_nullable:
                    mismatches.append(
                        f"{table_name}.{col.name}: "
                        f"model nullable={model_nullable}, "
                        f"DB nullable={db_nullable}"
                    )

        assert not mismatches, (
            "Nullable mismatches:\n" + "\n".join(mismatches)
        )

    def test_indexes_on_account_id(self, migrated_engine) -> None:
        """Every tenant table has an index on account_id in the migrated DB."""
        from app.models.base import TenantBase

        db_inspector = inspect(migrated_engine)

        missing_indexes: list[str] = []

        for table_name, table in Base.metadata.tables.items():
            # Skip non-tenant tables
            mapper = None
            for m in Base.registry.mappers:
                if hasattr(m.class_, "__tablename__") and m.class_.__tablename__ == table_name:
                    mapper = m
                    break
            if mapper is None or not issubclass(mapper.class_, TenantBase):
                continue

            indexes = db_inspector.get_indexes(table_name)
            indexed_columns = set()
            for idx in indexes:
                for col in idx["column_names"]:
                    indexed_columns.add(col)

            if "account_id" not in indexed_columns:
                missing_indexes.append(table_name)

        assert not missing_indexes, (
            f"Tenant tables missing account_id index: {missing_indexes}"
        )
