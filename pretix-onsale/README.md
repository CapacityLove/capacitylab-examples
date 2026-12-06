# pretix on-sale

Case study: https://capacitylab.dev/blog/pretix-onsale/ ([Markdown](https://capacitylab.dev/docs/cases/pretix-onsale.md))

- `LOAD-widget/`: the naive test, one public product-list URL every iteration (`check` warns that a cache may answer it).
- `LOAD-onsale/`: the funnel. `browse 50 / reserve_only 15 / buy_ticket 35`; the team API token is the secret `PRETIX_API_TOKEN`; each buyer gets a `uuid` cart id and an e-mail built with `template`; `checks` read the body, because pretix answers a failed reservation with `200` and `success: false`.
- `stand/`: `fly.before.toml` (3 sync workers, Celery on the web machine), `fly.split.toml` and `fly.toml` (web with 5 workers, Celery on its own machine), Postgres and Redis apps, the seed (`seed/`) and DB profiling scripts.
- `runs/`: `01`–`08` in the order of the case study; `03-diag-samples.txt` and `05-diag-15-split.txt` are the machine samples quoted there.
- `bench/mark_paid/`: follow-up interleaved A/B benchmark, analysis script, and raw samples for the [`mark_paid` double-prefetch fix](https://github.com/oleglugov09-ship-it/pretix/commit/6d4914a4112f9a21d3274ce89db98ff6c34ddead) (+12/−2 in `src/pretix/api/views/order.py`).
