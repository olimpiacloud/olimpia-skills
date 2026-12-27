# Postgres, Redis, buckets and email

## Contents
- Connecting apps
- Postgres: ORMs, migrations and SQL
- Postgres extensions
- Logical replication (CDC)
- Postgres backups
- Redis
- Buckets
- Email
- Public access from outside Olimpia

## Connecting apps

`connect_resource(app, kind, name)` writes the variables into the app and redeploys it (`redeploy=false` skips that). `create_resource(..., connect_to_app=app)` writes them without deploying: call `deploy(app)` afterwards.

| Kind | Variables |
| --- | --- |
| postgres | `DATABASE_URL` (force another name with `env_key`; it replaces a variable with that name) |
| redis | `REDIS_URL` (`env_key` works the same) |
| bucket | `AWS_ENDPOINT_URL_S3`, `AWS_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `BUCKET_NAME` |
| email | `EMAIL_API_KEY`, `EMAIL_API_URL`, `EMAIL_DOMAIN` |

When the app already has a variable with a default name, the new ones get the resource name as suffix (`DATABASE_URL_MAIN`); `env_keys` in the reply lists the names used, so point the code at them. Rotating a password or bucket keys updates the apps that use it; they need a deploy to pick it up.

These are internal URLs on Olimpia's private network: no TLS parameters needed, and they do not work from the user's machine. One app can use several resources; a resource can be shared by several apps.

## Postgres

- Version 18. User `app` owns the database `app` and is not a superuser (no `ALTER SYSTEM`, no extensions outside the catalog). Nothing on Olimpia needs a superuser: extensions, `pg_cron` and publications are created through the tools below. `app` can still run `CREATE EXTENSION` itself for trusted contrib ones (`pgcrypto`, `citext`, `pg_trgm`, `unaccent`, `hstore`, `uuid-ossp`).
- Starting capacity: 8 GiB of memory and 4 CPUs (512 MB and 1 CPU on the trial), and 20 connections for `app`; outside the trial it is increased on request at hola@olimpia.dev. During a deploy the old and the new version of an app are connected at the same time, so keep each app's pool at 10 or less, and lower when several apps share the database (`too many connections for role "app"` otherwise).
- pgvector: `create_resource(kind="postgres", name, extensions=["vector"])` (or `vector=true`), or `set_extension(database, name="vector", enabled=true)` on an existing database. See [Postgres extensions](#postgres-extensions).
- Prisma: `DATABASE_URL` works as is. Run migrations at start (`"start": "prisma migrate deploy && node server.js"`): the build runs on separate machines and cannot reach the database.
- Drizzle, Knex, TypeORM, SQLAlchemy, Django, Ecto, sqlx: read `DATABASE_URL`; run migrations on start or as a release step in the start command.
- Inspect with `list_tables` and `query_postgres(database, sql)`, which is read-only: it accepts one SELECT/WITH/VALUES query (or EXPLAIN) of up to 100 KB, with an 8 s timeout, and returns up to 200 rows or 256 KB as JSON (`truncated: true` when cut).
- `execute_postgres(database, sql, confirm="<database name>")` runs any statements separated by `;` in one transaction with a 30 s timeout, as the `app` role, and returns only `rows_affected` of the last one. Use it for quick fixes or seeding; prefer the app's migrations for schema changes. Ask the user before every write and pass `confirm` only after they approve it.

## Postgres extensions

Databases created since 2026-12-05 run Olimpia's Postgres 18 image with pgvector and a fixed catalog of 37 extensions: `vector`, `pg_cron`, `pg_stat_statements`, `postgis` (+ `postgis_raster`, `postgis_topology`), `h3`, `h3_postgis`, `pg_partman`, `pg_repack`, `hypopg`, `pg_ivm`, `pg_uuidv7`, `hll`, `tdigest`, `pg_buffercache`, `pgstattuple`, `pg_prewarm`, `postgres_fdw`, `dblink` and contrib ones (`pg_trgm`, `citext`, `hstore`, `unaccent`, `pgcrypto`, `uuid-ossp`, `btree_gin`, `btree_gist`, `ltree`, `fuzzystrmatch`, `intarray`, `cube`, `earthdistance`, `isn`, `seg`, `tablefunc`, `moddatetime`). Nothing that runs shell, reads files or makes HTTP calls (`unknown_extension`).

- Pick them at creation with `create_resource(kind="postgres", name, extensions=["pg_cron", "postgis"])`, or later with `set_extension(database, name, enabled=true)`. `list_extensions(database)` shows the catalog with versions and what is installed. Changes apply at once, no restart.
- Olimpia creates the extension and grants `app` what it needs (the `cron` schema, `pg_read_all_stats` for `pg_stat_statements`, the `topology` schema, `postgres_fdw` usage). Never ask the user for a superuser or try `ALTER ROLE app SUPERUSER`.
- `pg_cron` jobs run in database `app` as `app`, in UTC, 4 at a time: `SELECT cron.schedule('cleanup', '0 3 * * *', $$DELETE FROM sessions WHERE expires_at < now()$$)` with `execute_postgres`, or from a migration.
- `set_extension(..., enabled=false, confirm="<database name>")` runs `DROP EXTENSION`; it fails with `extension_in_use` while a column, index or other extension depends on it. Dropping `pg_cron` deletes every job.
- Databases created before 2026-12-05 keep `postgres:18-alpine` or `pgvector/pgvector:pg18` (`image` in `get_project`) and only offer what that image has (contrib, plus `vector` on the pgvector one). `pg_cron`, `pg_stat_statements`, PostGIS and logical replication need the new image; moving is a dump and restore into a new database.

## Logical replication (CDC)

Databases created since 2026-12-05 have `wal_level=logical` (older ones answer `logical_replication_unavailable`). Consumers such as Google Datastream, Debezium, Fivetran or Airbyte read every change.

1. Consumers outside Olimpia need the database public: `set_public_access(public=true)` (ask first).
2. `set_replication(database, enabled=true)` creates the `cdc` user (REPLICATION, read access to the app's tables including future ones, 10 connections, its own password). `get_replication` returns the user and password: secrets.
3. `create_publication(database, name, tables?)`: without `tables` it covers every table, including future ones. From SQL the app can run `SELECT olimpia.create_publication('<name>')` (all tables). Names: lowercase letters, digits and `_`.
4. The slot uses `pgoutput`. Debezium creates it; Datastream, Fivetran and Airbyte expect it to exist: the user creates it connected as `cdc` (`app` cannot): `SELECT pg_create_logical_replication_slot('<slot>', 'pgoutput')`. Slot names cannot start with `olimpia`.

- Tables without a primary key (`tables_without_key` in `get_replication`) make `UPDATE` and `DELETE` fail while an all-tables publication exists: add a primary key or run `ALTER TABLE <table> REPLICA IDENTITY FULL`.
- Slots survive failovers (delivery is at least once, so consumers may see a few changes twice). Olimpia never drops them for size, and the WAL they retain counts as the database's storage: suggest `drop_replication_slot(database, name, confirm)` for slots that are inactive or no longer used (`retained_bytes`, `active` in `get_replication`). The consumer then has to start over with a new snapshot.
- `set_replication(enabled=false, confirm)` drops the `cdc` user and disconnects consumers; publications and slots stay (and keep retaining WAL).
- Datastream (tested end to end into BigQuery): host `db.olimpia.cc`, port 5432, user `cdc.pg-<id>`, database `app`, encryption with server verification using the ISRG Root X1 CA and server hostname `db.olimpia.cc`, IP allowlisting connectivity (no private connectivity), and the slot and publication names from Olimpia.

## Postgres backups

A database has no backups until they are configured: suggest it for any database whose data matters. `set_backups` schedules dumps (`.sql.gz`) of a database into a bucket the user controls:

- **Olimpia bucket:** `set_backups(database, bucket="backups")`. Use an existing bucket of the same project, or create one with `create_resource(kind="bucket")` if the user agrees.
- **External S3** (AWS S3, Backblaze B2, MinIO or any S3-compatible service): `set_backups(database, endpoint="https://s3.us-east-1.amazonaws.com", s3_bucket, access_key_id, secret_access_key, region?, confirm="<database name>")`. The endpoint is a public https URL without path; region defaults to `auto`. The key needs list, read and write on that bucket. Ask the user for the credentials, never invent them, and pass `confirm` only after they approved sending the backups there.
- `schedule` is a 5-field cron in UTC with a fixed minute, at most hourly (default `0 3 * * *`, daily at 03:00 UTC). `keep` is how many backups to keep, 1-90 (default 7); older ones are deleted. Files go to `<database host>/<folder>/` in the bucket (`folder` defaults to `backups`).
- Olimpia lists the bucket before saving; `backup_unreachable` means wrong endpoint, region, bucket or key permissions.
- Once configured, omitted fields keep their values: `set_backups(database, schedule="0 */6 * * *")` only changes the schedule.
- `run_backup(database)` makes one now, at most once every 10 minutes per database: run it after configuring to verify, and before risky migrations. `get_backups` shows the configuration and the latest files.
- `disable_backups(database, confirm=<name>)` stops the schedule; files already in the bucket stay. Ask first.

To restore, the user downloads a file from the dashboard (Postgres → Backups) or from the bucket. Then, with the target database public (`set_public_access`, ask first, turn it off afterwards): `gunzip -c backup.sql.gz | psql "<public_url>"` with `sslmode=require`.

## Redis

- Version 8, persisted to disk (AOF), no eviction: keys are never dropped, which suits queues (BullMQ, Sidekiq, Celery).
- The trial holds one (`plan_limit` on the second).
- Limits: 2 GiB of memory, 2 CPUs and 1 GB of data (`maxmemory`). Past 1 GB, writes fail with `OOM command not allowed when used memory > 'maxmemory'` while reads keep working: delete keys or set TTLs, since nothing is evicted. For a cache, set a TTL on every key.
- User `default`; admin commands (`CONFIG`, `ACL`, `SHUTDOWN`) and `MIGRATE` are disabled.
- Use `REDIS_URL` as is (`redis://default:...@host:6379`).

## Buckets

S3-compatible storage. Each bucket has its own access key limited to it. The trial holds one bucket of 1 GB: past it, uploads answer `403 AccessDenied` until there is room or the user chooses a plan; reads and deletes keep working. Any S3 SDK works:

```js
import { S3Client, PutObjectCommand } from "@aws-sdk/client-s3";
const s3 = new S3Client({});
await s3.send(new PutObjectCommand({ Bucket: process.env.BUCKET_NAME, Key: "a.txt", Body: "hola" }));
```

The AWS SDKs read `AWS_ENDPOINT_URL_S3` and `AWS_REGION` (`auto`) automatically. For browser uploads, generate presigned URLs in the app. `set_public_access(kind="bucket", name, public=true, confirm="<bucket name>")` makes every object readable by anyone with its URL (`public_url` in `get_connection`): ask the user first.

## Email

Transactional email from a domain the user owns. Not on the trial (`plan_limit`). One domain per `create_resource(kind="email", name="mail.example.com")`; prefer a subdomain so its reputation stays apart from the user's mailbox. A domain exists once in all of Olimpia (`domain_taken` otherwise) and cannot be under olimpia.dev or olimpia.cc.

1. `create_resource` returns `dns_records` (DKIM and SPF TXT, an MX, and a recommended `_dmarc` TXT). Names are relative to the domain's zone. Ask the user to create them; you cannot.
2. `get_connection(kind="email", name)` checks them again on every call. `status`: `NOT_STARTED` or `FAILED` (records missing or wrong), `PENDING` (checking), `SUCCESS` (verified). Sending is rejected until `SUCCESS`.
3. `connect_resource(app, kind="email", name)` injects the variables and redeploys.

The app sends with any HTTP client:

```js
const res = await fetch(`${process.env.EMAIL_API_URL}/v1/emails`, {
  method: "POST",
  headers: { Authorization: `Bearer ${process.env.EMAIL_API_KEY}`, "Content-Type": "application/json" },
  body: JSON.stringify({
    from: `App <no-reply@${process.env.EMAIL_DOMAIN}>`,
    to: "user@example.com",
    subject: "Welcome",
    html: "<p>Hi</p>",
  }),
});
const { emailId } = await res.json();
```

- Body: `from` (an address at the key's domain), `to`, `subject`, `html` and/or `text`, optional `cc`, `bcc`, `replyTo`, `headers`, `attachments` (`[{ filename, content: base64 }]`). Unknown fields are rejected, and `headers` only takes `List-*` (such as `List-Unsubscribe`), `References`, `In-Reply-To` and `X-*`.
- 1 to 50 recipients per email (to + cc + bcc). `POST /v1/emails/batch` takes an array of up to 100 emails. `GET /v1/emails/<emailId>` returns its delivery events.
- 3,000 recipients per team per month, counting to + cc + bcc (`429` beyond that; rejected sends do not count).
- Errors are `{ "error": { "code", "message" } }`: `401` bad key, `403` wrong sender domain, unverified or suspended domain, `400` invalid body or header, `429` monthly limit, `502` email service unavailable (retry later).
- A domain is suspended automatically when, with 50+ emails in the last 7 days, bounces exceed 10 % or complaints 0.3 %; only Olimpia support reactivates it. Send only to addresses that signed up, and do not retry addresses that bounced.
- `get_usage` reports the recipients sent this month and the limit. Never print `EMAIL_API_KEY`; it is a secret.

## Public access from outside Olimpia

By default Postgres and Redis only accept connections from the user's apps on Olimpia. To connect from a laptop, a BI tool or another cloud, ask the user, then `set_public_access(kind, name, public=true, confirm="<name>")` (or `create_resource(..., public=true)` for a new one) and use `public_url` from `get_connection`:

- Host `pg-<id>.db.olimpia.cc:5432` / `rd-<id>.db.olimpia.cc:6379`, TLS required with SNI.
- Postgres: `sslmode=require`, libpq 14 or newer (`psql`, recent drivers). Plaintext connections are refused.
- Postgres clients that do not send SNI (old JDBC, Google Datastream, AWS DMS, some BI tools): `public_url_without_sni`, which is `postgresql://app.pg-<id>:<password>@db.olimpia.cc:5432/app?sslmode=require` (same port and password; `pg-<id>` is the first label of the public host). The replication user is `cdc.pg-<id>`. If the client cannot change the user, keep `app` and pass `options=olimpia=pg-<id>`.
- Redis: `rediss://` scheme.

Turn it off again when it is no longer needed.
