# Database

## Development

Default `DATABASE_URL`:

```dotenv
DATABASE_URL=sqlite+aiosqlite:///./ai_universe.db
```

For local convenience only, `AUTO_CREATE_SCHEMA=true` calls
`Base.metadata.create_all()` at startup. This is **not** the production path.

## Production

Use PostgreSQL:

```dotenv
DATABASE_URL=postgresql+asyncpg://user:password@host:5432/ai_universe
AUTO_CREATE_SCHEMA=false
```

Apply migrations before starting the application:

```bash
cd backend
alembic upgrade head
```

## Migrations

```bash
# create a migration after changing models
alembic revision --autogenerate -m "describe change"

# inspect and edit the generated file, then
alembic upgrade head

# roll back one revision
alembic downgrade -1
```

The migrations are:

1. `3da330825a35_initial_schema.py`
2. `8694e2872d52_add_spend_reservations_and_cost_tracking.py`
3. `e426be15dfcc_add_invitations.py`

CI applies upgrade → downgrade → re-upgrade to a fresh SQLite database. The
second migration adds `usage_records.cost_known`, `usage_budgets`, and
`usage_reservations`; it backfills existing usage rows with `cost_known=false`
so unknown historical costs are not treated as zero. The third adds the
hashed, expiring, single-use `invitations` table.

## Backup and recovery

SQLite (development):

```bash
sqlite3 backend/ai_universe.db ".backup 'ai_universe-backup.db'"
```

PostgreSQL (example):

```bash
pg_dump --format=custom --file=ai_universe.dump "$DATABASE_URL"
pg_restore --clean --if-exists --dbname="$DATABASE_URL" ai_universe.dump
```

Store backups encrypted and outside the repository. Test restores regularly.
