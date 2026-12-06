# Medusa shop behind an nginx cache

Case study: https://capacitylab.dev/docs/cases/shop-cache-gate.md

- `LOAD-naive/`: the home page only (categories, first 24 products): the same two URLs every iteration. It measured nginx.
- `LOAD-shop/`: catalog traffic, `browse 45 / product 25 / search 20 / cart 10`. Categories and products are `pick`ed from the shop's own answers, so the folder runs against any database. Steps that feed a `pick` ask for `fields=id`: a step output is capped at 4 KB. Search is `GET /store/products?q=`.
- `LOAD-shop-search/`: the same with search through Medusa's Search module (`POST /store/search`), and a `release` profile (`rps: 20, duration: 5m, gate: true`) used as the CI gate.
- `stand/`: Medusa, Postgres and Redis apps, the nginx edge (`nginx.cache.conf` is the good config, `nginx.nocache.conf` the regression with `proxy_cache off`), `scripts/fly-profile.sh` (restore `small` or `large` from a snapshot, flush Redis, restart), and `search-indexes.sql`, the trigram indexes that did not help.
- `runs/`: `01` naive, `02` small database, `03` large cold, `05` large warm, `07`/`08` after the search fix, `10` good release (pinned baseline), `12` cache-off release (gate failed, exit code 3), `14` cache restored; `*.md` are the gate summaries as CI would publish them.
