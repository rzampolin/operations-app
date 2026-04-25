# ClientFlow

Ops automation for small businesses. Each customer company connects a dedicated
Google Workspace user (e.g., `ops@theircompany.com`), and ClientFlow handles
their scheduling, invoicing, and client communication on behalf of that
persona.

This is **not** a consumer SaaS where individuals connect their personal
Google account. It is a per-company tool: one Google connection serves the
whole business, and multiple team members can log in and direct it.

## Status

Phase 1 complete. The foundation — multi-tenant data model, tenant isolation
guards, deployment configs — is in place and tested. Auth, OAuth, and
business features are not yet built. See the build plan below for what's next.

## Architecture: tenant isolation

The most important pattern in this app. Read this before writing any code that
touches the database.

Every tenant-owned model inherits from `TenantBase`, which auto-injects an
indexed `account_id` foreign key. Two SQLAlchemy event listeners enforce
tenant scoping at the session layer:

**Write side (`before_flush`).** Every insert of a `TenantBase` object is
inspected before it reaches the database. If the object has no `account_id`,
or its `account_id` doesn't match the current request context, the flush
raises a `ValueError`. Fail-closed: if context isn't set, writes are
rejected.

**Read side (`do_orm_execute`).** Every ORM `SELECT` against a `TenantBase`
subclass has a `WHERE account_id = :ctx` clause auto-injected via
`with_loader_criteria`. Developers writing `session.execute(select(Customer))`
get the filter for free — they cannot forget it.

Context is set per-request via a context variable (`_current_account_id`).
Middleware sets it from the authenticated session before route handlers run.
For admin CLI use, an explicit bypass flag is available (`_unsafe_no_tenant_check=True`)
which is grep-able and obviously exceptional.

**What's enforced:** ORM inserts, ORM selects, ORM-managed relationship loads.
**What's not enforced:** raw SQL via `text()` and Core-level queries against
table objects. These are the developer's responsibility — prefer the ORM.

The `Account` model itself is intentionally not a `TenantBase` (it *is* the
tenant boundary, not a thing inside one). A meta-test verifies this.

## Domain model

Two layers of "customer" — naming matters:

- **Account** — a customer company using ClientFlow. The tenant boundary.
- **GoogleConnection** — the Account's connected Google Workspace ops user
  (encrypted access + refresh tokens). 1:1 with Account.
- **TeamMember** — a human at the Account who logs into the app.
  Roles: owner, admin, member.
- **Customer** — a customer *of* the Account (i.e., the Account's clients).
  This is who gets invoiced, scheduled with, and emailed.
- **Project, TimeEntry, Invoice, LineItem, Appointment, MessageLog, AuditLog**
  — all `TenantBase`, all scoped to an Account.

## Stack

- Python 3.11+, FastAPI
- PostgreSQL 16, SQLAlchemy 2.x async, Alembic
- Authlib (Google OAuth), Argon2 (password hashing), Fernet (token encryption)
- Jinja2 + WeasyPrint (invoice PDFs)
- HTMX + Alpine.js + Tailwind (server-rendered frontend, no SPA build)
- pytest, ruff, mypy, structlog

## Local development

Prerequisites: Docker Desktop, Python 3.11+ (only if you want to run pytest
outside Docker).

```bash
cp .env.example .env        # fill in any blanks
docker compose up           # Postgres + web on :8000, hot reload, migrations run on boot
```

Hit `http://localhost:8000/healthz` — should return `{"status": "healthy", ...}`.

### Running tests

```bash
docker compose exec web pytest -v
```

The test suite includes:

- `test_tenant_isolation.py` — 13 tests proving the guard works on both
  read and write paths, with a fail-closed default and an explicit bypass.
  Most important file in the project.
- `test_migration_schema.py` — runs `alembic upgrade head` against a
  scratch database and confirms the migrated schema matches the ORM models
  (tables, columns, nullable, account_id indexes). Catches the case where
  someone adds a model field but forgets to generate a migration.
- `test_health.py` — smoke test for `/healthz`.

### Database migrations

All schema changes go through Alembic. Never use `Base.metadata.create_all()`
in app code.

```bash
docker compose exec web alembic revision --autogenerate -m "add foo to bar"
docker compose exec web alembic upgrade head
```

After generating a migration, run `pytest tests/test_migration_schema.py`
to confirm the migration matches the models.

## Deployment

ClientFlow is deployable two ways from the same codebase.

### Hosted mode (operator runs it)

The operator runs ClientFlow on their own infra and onboards customer
Accounts. Customers don't think about deployment — they just log in.

Targets: Render.com or Fly.io (configs included for both).

**Render:**
```bash
# Push to a GitHub repo connected to Render
# render.yaml provisions web service + managed Postgres + env vars
```

**Fly:**
```bash
fly launch          # uses fly.toml
fly postgres create
fly deploy
```

Either way, set these env vars in the host:

- `DATABASE_URL` (provided by managed Postgres)
- `SECRET_KEY` (32+ random bytes)
- `TOKEN_ENCRYPTION_KEY` (Fernet key — generate with
  `python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"`)
- `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` (from Google Cloud Console)
- `APP_URL` (your domain, e.g. `https://app.clientflow.io`)

A custom domain is required before Google OAuth verification is possible.

### Self-hosted mode (customer runs it)

A security-conscious customer can deploy ClientFlow inside their own infra,
using their own Google Cloud project. **This path avoids Google OAuth
verification entirely** because their OAuth consent screen is configured as
"Internal" (restricted to their Workspace), and Internal apps don't require
verification.

```bash
git clone <repo>
cp .env.example .env       # fill in their own values
docker compose up -d
```

The customer is responsible for hosting, backups, and their Google Cloud
project (see the OAuth setup section below).

## Google Cloud setup

Both deployment modes need a Google Cloud project. The two modes differ in
how the OAuth consent screen is configured.

### Hosted mode (operator)

1. Go to [console.cloud.google.com](https://console.cloud.google.com), create
   a project ("clientflow-prod").
2. Enable the Gmail API, Google Calendar API, and Google Drive API.
3. Configure the OAuth consent screen as **External**.
4. Add the scopes:
   - `gmail.send`, `gmail.compose`, `gmail.readonly`, `gmail.modify`
   - `calendar.events`
   - `drive.file`
   - `userinfo.email`, `userinfo.profile`
5. While in test mode (default), add each Account's ops Google user email
   as a test user in the consent screen. Up to 100 test users.
6. Create OAuth 2.0 Client ID credentials, type "Web application". Set
   the authorized redirect URI to `{APP_URL}/auth/google/callback`.
7. Copy the client ID and secret into `GOOGLE_CLIENT_ID` and
   `GOOGLE_CLIENT_SECRET` env vars on the host.

**Verification reality check.** Test mode is fine up to ~50 customers. Beyond
that, public launch requires going through Google's OAuth verification (free,
4-6 weeks) plus a CASA security assessment from a third-party assessor
(~$3K-$15K depending on scope tier, redone annually). Budget for this before
you market the product publicly. While in test mode, end users see a
"Google hasn't verified this app" warning screen — fine for hand-onboarded
beta customers, deadly for cold sign-ups.

### Self-hosted mode (customer)

The advantage of self-hosted is that the OAuth consent screen is set to
**Internal**, which means no Google verification is required at all.

1. Customer creates a Google Cloud project inside their Workspace org.
2. Enables the same APIs (Gmail, Calendar, Drive).
3. Configures the OAuth consent screen as **Internal** — this restricts the
   app to users in their Workspace and removes the verification requirement.
4. Adds the same scopes.
5. Creates Web application OAuth credentials with redirect URI pointing at
   their self-hosted instance.
6. Sets `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET`, and
   `GOOGLE_OAUTH_MODE=self_hosted` in their `.env`.

The dedicated ops Google Workspace user (e.g., `ops@theircompany.com`) is
created in their Workspace admin console. ClientFlow authenticates as that
user — emails are sent from that address, calendar events appear on that
user's calendar.

## Onboarding (admin-invite model)

There is no public signup page. Accounts are created by ClientFlow operators
via the admin CLI:

```bash
docker compose exec web python -m scripts.admin_cli create-account \
    --business-name "FriendCorp" \
    --owner-email "alex@friendcorp.com"
```

This sends a magic-link invite to the owner. They click the link, set a
password, complete the first-run wizard (business info, tax rate, working
hours, timezone), and connect Google.

The owner can then invite additional team members from the app UI.

## Project layout