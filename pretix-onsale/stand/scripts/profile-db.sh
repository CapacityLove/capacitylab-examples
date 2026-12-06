#!/bin/sh
# Snapshot and reset the CapacityLab tickets demo (pretix) data profile on Railway.
# Run from the repo root with the Railway CLI linked to capacitylab-demo-tickets.
# Nothing secret is printed: passwords stay inside the containers' own environment.
#
#   scripts/profile-db.sh snapshot   # railway -> railway_seed (once, after seeding)
#   scripts/profile-db.sh reset      # railway_seed -> railway, flush Redis, restart pretix
#   scripts/profile-db.sh counts     # events/items/quotas/orders/positions/carts + DB size
#
# Both copy with CREATE DATABASE ... TEMPLATE (a file-level copy inside the Postgres
# container): no dump, no reseed. While the copy runs pretix answers 5xx until the restart.
set -eu
action="${1:-}"
pretix=pretix; postgres=Postgres; redis=Redis

psql_admin() {
  railway ssh --service "$postgres" -- sh -c "psql -U postgres -d postgres -v ON_ERROR_STOP=1 -Atc \"$1\""
}
fence='ALTER DATABASE railway ALLOW_CONNECTIONS false; SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity WHERE datname = '"'railway'"' AND pid <> pg_backend_pid();'

case "$action" in
  snapshot)
    psql_admin "DROP DATABASE IF EXISTS railway_seed;"
    psql_admin "$fence"
    psql_admin "CREATE DATABASE railway_seed TEMPLATE railway;" || true
    psql_admin "ALTER DATABASE railway ALLOW_CONNECTIONS true;"
    psql_admin "SELECT pg_size_pretty(pg_database_size('railway_seed'));"
    ;;
  reset)
    psql_admin "SELECT 1 FROM pg_database WHERE datname = 'railway_seed';" | grep -q 1 \
      || { echo "no railway_seed snapshot on $postgres" >&2; exit 1; }
    psql_admin "$fence"
    psql_admin "DROP DATABASE railway;"
    psql_admin "CREATE DATABASE railway TEMPLATE railway_seed;"
    # cache (db 0), celery results (1) and broker (2) and sessions all live in this Redis
    railway ssh --service "$redis" -- sh -c 'redis-cli -a "$REDIS_PASSWORD" --no-auth-warning FLUSHALL'
    # The CLI can hang after the restart went through.
    timeout 120 railway restart --service "$pretix" --yes || true
    ;;
  counts)
    railway ssh --service "$postgres" -- sh -c "psql -U postgres -d railway -Atc \"SELECT 'events', count(*) FROM pretixbase_event UNION ALL SELECT 'items', count(*) FROM pretixbase_item UNION ALL SELECT 'quotas', count(*) FROM pretixbase_quota UNION ALL SELECT 'orders', count(*) FROM pretixbase_order UNION ALL SELECT 'orders_paid', count(*) FROM pretixbase_order WHERE status = 'p' UNION ALL SELECT 'positions', count(*) FROM pretixbase_orderposition UNION ALL SELECT 'cart_positions', count(*) FROM pretixbase_cartposition UNION ALL SELECT 'arena_2026_positions', count(*) FROM pretixbase_orderposition p JOIN pretixbase_order o ON o.id = p.order_id JOIN pretixbase_event e ON e.id = o.event_id WHERE e.slug = 'arena-2026' UNION ALL SELECT 'db_bytes', pg_database_size('railway')\""
    ;;
  *) echo "usage: $0 snapshot|reset|counts" >&2; exit 2 ;;
esac
