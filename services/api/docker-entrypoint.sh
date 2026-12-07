#!/bin/sh
set -eu

# On a new database this applies the baseline. On an established database the
# one-time deployment procedure stamps the baseline first; thereafter this is
# idempotent and applies only later, reviewed migrations.
alembic upgrade head
exec "$@"
