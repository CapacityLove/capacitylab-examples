#!/bin/bash
# fly.io stand: snapshot <small|large> | use <small|large> | counts <small|large>
# use: stop Medusa, restore shop_<p> from shop_<p>_seed, point Medusa at it, flush Redis,
# restart nginx (empty cache), start Medusa and wait until the store API answers.
set -euo pipefail
cd "$(dirname "$0")/.."
R=$(cat .secrets/fly-suffix); APP=clab-shop-$R; DB=clab-shop-db-$R; RD=clab-shop-redis-$R; EDGE=clab-shop-edge-$R
p=${2:-}; case "$p" in small|large) ;; *) echo "usage: $0 snapshot|use|counts small|large" >&2; exit 2;; esac
psql_() { fly ssh console -a $DB -C "psql -U medusa -d postgres -v ON_ERROR_STOP=1 -Atc \"$1\"" 2>/dev/null; }
machines() { fly machines list -a "$1" --json | python3 -c 'import json,sys;print(" ".join(m["id"] for m in json.load(sys.stdin)))'; }
fence() { psql_ "SELECT count(pg_terminate_backend(pid)) FROM pg_stat_activity WHERE datname IN ('shop_$p','shop_${p}_seed') AND pid<>pg_backend_pid();" >/dev/null; }
wait_api() {
  for i in $(seq 1 60); do
    c=$(curl -s -o /dev/null -w "%{http_code}" -H "x-publishable-api-key: $(cat .secrets/fly-pk-$p)" "https://$EDGE.fly.dev/store/regions")
    [ "$c" = 200 ] && { echo "$1 $p: store API answers"; return 0; }; sleep 5
  done; echo "store API did not answer" >&2; return 1; }
case "$1" in
  snapshot)
    fly machine stop $(machines $APP) -a $APP >/dev/null; fence
    psql_ "DROP DATABASE IF EXISTS shop_${p}_seed;"; psql_ "CREATE DATABASE shop_${p}_seed TEMPLATE shop_$p;"
    for m in $(machines $APP); do fly machine start $m -a $APP >/dev/null; done; wait_api snapshot ;;
  use)
    fly machine stop $(machines $APP) -a $APP >/dev/null; fence
    psql_ "DROP DATABASE IF EXISTS shop_$p;"; psql_ "CREATE DATABASE shop_$p TEMPLATE shop_${p}_seed;"
    fly ssh console -a $RD -C "redis-cli FLUSHALL" >/dev/null 2>&1
    fly secrets set -a $APP DATABASE_URL="postgres://medusa:$(cat .secrets/fly-db-password)@$DB.internal:5432/shop_$p?sslmode=disable" >/dev/null 2>&1 || true
    for m in $(machines $APP); do fly machine start $m -a $APP >/dev/null 2>&1 || true; done
    for m in $(machines $EDGE); do fly machine restart $m -a $EDGE >/dev/null; done
    wait_api use ;;
  counts)
    fly ssh console -a $DB -C "psql -U medusa -d shop_$p -Atc \"select (select count(*) from product), (select count(*) from product_variant), (select count(*) from \\\"order\\\"), (select count(*) from cart), pg_size_pretty(pg_database_size('shop_$p'))\"" 2>/dev/null ;;
esac
