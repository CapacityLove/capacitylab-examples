#!/bin/bash
# snapshot | reset | counts for the fly.io stand (apps clab-pretix{,-db,-redis}-<suffix>).
# reset: stop pretix, copy pretix_seed over pretix, flush Redis, start pretix, wait for the API.
set -euo pipefail
cd "$(dirname "$0")/.."
R=$(cat .secrets/fly-suffix); APP=clab-pretix-$R; DB=clab-pretix-db-$R; RD=clab-pretix-redis-$R
M=$(fly machines list -a $APP --json | python3 -c 'import json,sys;print(" ".join(m["id"] for m in json.load(sys.stdin)))')
psql_() { fly ssh console -a $DB -C "psql -U pretix -d postgres -v ON_ERROR_STOP=1 -c \"$1\""; }
fence() { psql_ "SELECT pg_terminate_backend(pid) FROM pg_stat_activity WHERE datname IN ('pretix','pretix_seed') AND pid<>pg_backend_pid();" >/dev/null; }
case "${1:-}" in
  snapshot)
    fly machine stop $M -a $APP >/dev/null; fence
    psql_ "DROP DATABASE IF EXISTS pretix_seed;"; psql_ "CREATE DATABASE pretix_seed TEMPLATE pretix;"
    for m in $M; do fly machine start $m -a $APP >/dev/null; done ;;
  reset)
    fly machine stop $M -a $APP >/dev/null; fence
    psql_ "DROP DATABASE pretix;"; psql_ "CREATE DATABASE pretix TEMPLATE pretix_seed;"
    fly ssh console -a $RD -C "redis-cli FLUSHALL" >/dev/null
    for m in $M; do fly machine start $m -a $APP >/dev/null; done ;;
  counts)
    fly ssh console -a $DB -C "psql -U pretix -d pretix -Atc \"SELECT count(*) FROM pretixbase_order\"" ; exit 0 ;;
  *) echo "usage: $0 snapshot|reset|counts" >&2; exit 2 ;;
esac
for i in $(seq 1 30); do
  c=$(curl -s -o /dev/null -w "%{http_code}" "https://$APP.fly.dev/capacitylab-live/arena-2026/widget/product_list")
  [ "$c" = 200 ] && { echo "$1 done, API answers"; exit 0; }; sleep 5
done
echo "API did not answer after $1" >&2; exit 1
