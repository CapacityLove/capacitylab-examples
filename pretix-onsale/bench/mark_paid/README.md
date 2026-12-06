# `mark_paid`: do not load the order's prefetches twice

This folder holds everything needed to verify the numbers for the pretix `mark_paid` change: the benchmark script, the raw samples, and the analysis script.

The change itself lives as a single clean commit (+12/−2 in `src/pretix/api/views/order.py`) on top of pretix master `2c580d0`:

- Commit: [`6d4914a` — `API: do not prefetch order relations twice in mark_paid`](https://github.com/oleglugov09-ship-it/pretix/commit/6d4914a4112f9a21d3274ce89db98ff6c34ddead)
- Branch: [`oleglugov09-ship-it/pretix@api-mark-paid-skip-prefetch`](https://github.com/oleglugov09-ship-it/pretix/tree/api-mark-paid-skip-prefetch)

## The change

`POST /api/v1/organizers/{o}/events/{e}/orders/{code}/mark_paid/` starts with `self.get_object()`. That uses `get_queryset()`, which prefetches fees, payments, refunds, and positions with check-ins, print logs, items and answers for the serializer. `mark_paid` uses none of them before it changes the order: `pending_sum`, `order.payments.get()` and `order.payments.create()` query the database anyway. The response then comes from `self.retrieve()`, which calls `get_object()` again and loads the same prefetches a second time.

The commit adds `_get_order_without_prefetch()`. It does the same lookup as `get_object()`, but on `get_base_queryset()`: the same DRF `get_object_or_404`, which turns `TypeError`, `ValueError` and `ValidationError` into a 404, plus `filter_queryset()` and `check_object_permissions()`. `mark_paid` uses it for the change. The response still comes from `self.retrieve()`, so the output does not change.

## Result

pretix master `2c580d0` plus the change. 300 calls per variant per configuration.

The image for these numbers was built from an earlier version of commit 1 (`028730f`, named in the result files). That version used Django's `get_object_or_404` instead of DRF's. Only two lines differ: the `generics` import and the call. DRF's helper only adds a `try/except` around the same lookup, so the queries are the same and the numbers apply. The tests below ran on the code of commit 1 as it is now.

| Configuration | SQL queries per call | p50 before | p50 after | Paired difference, median [95% CI] |
|---|---|---|---|---|
| 2 positions, `send_email: false` | 83 → 74 | 188.0 ms | 160.2 ms (−14.8%) | −27.3 ms [−28.1, −26.5] |
| 2 positions, email rendered (API default) | 145 → 136–138 | 310.8 ms | 282.8 ms (−9.0%) | −29.1 ms [−30.3, −27.3] |
| 10 positions, `send_email: false` | 123 → 114 | 267.1 ms | 234.8 ms (−12.1%) | −31.8 ms [−33.5, −30.9] |

- The response bodies are identical in all configurations (volatile fields such as codes, secrets and timestamps removed; the script checks this).
- No drift. Medians by thirds of each run: 186/187/191 → 159/159/163 ms (p2), 309/312/312 → 278/285/284 ms (p2mail), 267/267/267 → 233/233/236 ms (p10).
- The query counts include the SAVEPOINT/RELEASE statements of the benchmark's rollback (see Method). They are the same for both variants.
- The test suites `tests/api/test_orders.py` and `tests/api/test_permissions.py` pass on the code of commit 1: **805 passed** (pytest 9.1, SQLite test settings, inside an image built with the repository's `Dockerfile`). They also passed on the earlier version used for the benchmark: 805 passed.
- flake8 and isort with the repository's `setup.cfg` report nothing for `src/pretix/api/views/order.py`.

The same change on the 2026.8.0 release, measured earlier with a simpler interleaved harness (no surrounding transaction, so no savepoint queries), gave 64 → 55 queries and p50 187.7 → 163.3 ms with 2 positions (−13%).

## Reproduce

On a checkout of [`api-mark-paid-skip-prefetch`](https://github.com/oleglugov09-ship-it/pretix/tree/api-mark-paid-skip-prefetch) with a working pretix development setup (see `doc/development/setup.rst`), point to `bench_mark_paid.py` from this folder (`BENCH=/path/to/capacitylab-examples/pretix-onsale/bench/mark_paid`):

```bash
cd src
PYTHONPATH=. python "$BENCH/bench_mark_paid.py" --n 300 --positions 2
PYTHONPATH=. python "$BENCH/bench_mark_paid.py" --n 300 --positions 2 --mail
PYTHONPATH=. python "$BENCH/bench_mark_paid.py" --n 300 --positions 10
python "$BENCH/analyze.py" "$BENCH/results"   # or the folder you passed to --out
```

The script uses `DJANGO_SETTINGS_MODULE` (default `pretix.settings`). It creates its own organizer, event, item, quota and API token inside a transaction and rolls everything back at the end, so it leaves nothing in the database. On plain master, which has no `_get_order_without_prefetch`, it measures only the current behaviour, so you can compare two checkouts as well.

Absolute times depend on the machine and the database. The query counts and the paired difference should not depend on them much. SQLite gives different query counts than PostgreSQL.

## Method

- **Requests run in-process** through Django's full middleware stack (`rest_framework.test.APIClient`), with no network, nginx or gunicorn. The timer covers only the `mark_paid` request.
- **Both variants run in the same process.** On every round the script swaps `EventOrderViewSet._get_order_without_prefetch` between the original `get_object` and the new method. The order of the two alternates between rounds. Sample *i* of "original" and of "patched" therefore come from the same round, and `analyze.py` treats them as paired.
- **Every sample starts from the same state.** Creating the pending order (via `POST /orders/`) and the `mark_paid` call run in a savepoint that is rolled back. Orders do not pile up in the quota during the run.
- 10 warm-up rounds are discarded. The seed is fixed (`--seed 1`).
- Because of the surrounding transaction, `on_commit` callbacks never fire. With `--mail` the email is rendered and stored, but the Celery task that sends it is not dispatched. This is the same for both variants.
- The 95% interval is a bootstrap of the median of paired differences: 10,000 resamples, seed 42, in `analyze.py`.

## Environment of the numbers above

- pretix built from [`api-mark-paid-skip-prefetch`](https://github.com/oleglugov09-ship-it/pretix/tree/api-mark-paid-skip-prefetch) with the repository's own `Dockerfile` (python:3.13-trixie). `production_settings`, `DEBUG=False`. pretix 2027.1.0.dev0, Python 3.13.18, Django 5.2.20, DRF 3.18.3.
- **Web machine:** fly.io `performance-2x` (2 dedicated vCPU, AMD EPYC, 4 GB), region `fra`. gunicorn was running with 4 idle workers next to the benchmark process.
- **Database:** PostgreSQL 16.16 on a separate fly.io `performance-1x` machine (1 vCPU, 2 GB), default configuration, reached over fly's private network. Redis 7 on a `shared-cpu-1x` machine.
- The full environment of each run is printed at the top of `results/*/stdout.txt` and stored in every JSON file.

## Files

- `bench_mark_paid.py`: the benchmark.
- `analyze.py`: recomputes the table from the raw samples.
- `results/{p2,p2mail,p10}/stdout.txt`: what the benchmark printed, including the environment.
- `results/{p2,p2mail,p10}/bench_mark_paid.{original,patched}.json`: every sample (ms, query count) and the environment.

## How this was found

A load test of a ticket on-sale (reserve → order → mark_paid → view, through the REST API) showed `mark_paid` as the most expensive step. We ran it with our own tool, CapacityLab. Tracing the SQL of a single call showed the order's prefetches loaded twice. Other actions that end in `self.retrieve()` (`mark_canceled`, `approve`, `extend`, …) follow the same pattern. They are not changed here, because some of them pass the order into services that iterate its positions.

**AI disclosure:** the profiling, the change, the benchmark and this text were done with Claude Code (Anthropic) and reviewed by me.
