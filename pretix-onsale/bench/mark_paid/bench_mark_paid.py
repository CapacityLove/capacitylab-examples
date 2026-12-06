"""
Benchmark for POST /api/v1/organizers/{o}/events/{e}/orders/{code}/mark_paid/

Self-contained: creates an organizer, event, item, quota and API token, creates a pending order through
the REST API, and calls mark_paid on it. Every sample (order + mark_paid) runs in a savepoint that is rolled
back, so all samples start from the same database state. The setup is rolled back at the end, so nothing is
left behind, and no Celery task is dispatched, since on_commit never fires.

On the PR branch both code paths are measured in one process, interleaved in alternating order:
  original = EventOrderViewSet.get_object()             (what master does)
  patched  = EventOrderViewSet._get_order_without_prefetch()
On master (no such method) only "original" is measured.

Run from the pretix source dir (src/), with the settings of your installation:
  DJANGO_SETTINGS_MODULE=pretix.settings python bench_mark_paid.py [--n 200] [--positions 2] [--mail]
or inside the docker image:
  python3 bench_mark_paid.py ...   (DJANGO_SETTINGS_MODULE=production_settings is preset there)

Prints the environment, a summary per variant, and writes every sample to bench_mark_paid.<variant>.json.
"""
import argparse
import json
import os
import platform
import random
import statistics
import subprocess
import sys
import time

ap = argparse.ArgumentParser()
ap.add_argument("--n", type=int, default=200, help="measured calls per variant")
ap.add_argument("--warmup", type=int, default=10, help="unmeasured calls per variant")
ap.add_argument("--positions", type=int, default=2, help="positions (tickets) per order")
ap.add_argument("--mail", action="store_true", help="let mark_paid render the 'order paid' email (send_email default)")
ap.add_argument("--seed", type=int, default=1)
ap.add_argument("--out", default=".")
args = ap.parse_args()

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "pretix.settings")
import django  # noqa: E402

django.setup()

from decimal import Decimal  # noqa: E402

from django.conf import settings  # noqa: E402
from django.db import connection, transaction  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402
from django.utils.timezone import now  # noqa: E402
from django_scopes import scopes_disabled  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

import pretix  # noqa: E402
from pretix.api.views.order import EventOrderViewSet as V  # noqa: E402
from pretix.base.models import Event, Item, Organizer, Quota, Team  # noqa: E402

PATCHED = getattr(V, "_get_order_without_prefetch", None)
VARIANTS = ["original", "patched"] if PATCHED else ["original"]


def git_rev():
    try:
        d = os.path.dirname(os.path.abspath(pretix.__file__))
        return subprocess.check_output(["git", "-C", d, "rev-parse", "HEAD"], stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return os.environ.get("PRETIX_COMMIT", "unknown (set PRETIX_COMMIT)")


def cpu_model():
    try:
        with open("/proc/cpuinfo") as f:
            return next(l.split(":", 1)[1].strip() for l in f if l.startswith("model name"))
    except Exception:
        return platform.processor() or "unknown"


class Rollback(Exception):
    pass


def run():
    random.seed(args.seed)
    o = Organizer.objects.create(name="Bench", slug=f"bench{random.randint(10**6, 10**7)}")
    e = Event.objects.create(organizer=o, name="Bench", slug="bench", date_from=now(), live=True,
                             presale_start=now(), plugins="pretix.plugins.manualpayment")
    item = Item.objects.create(event=e, name="GA", default_price=Decimal("69.00"), admission=True)
    q = Quota.objects.create(event=e, name="GA", size=None)
    q.items.add(item)
    t = Team.objects.create(organizer=o, name="bench", all_events=True,
                            limit_event_permissions={"event.orders:read": True, "event.orders:write": True})
    token = t.tokens.create(name="bench")
    c = APIClient()
    c.credentials(HTTP_AUTHORIZATION="Token " + token.token)
    base = f"/api/v1/organizers/{o.slug}/events/{e.slug}"
    body = None if args.mail else {"send_email": False}

    def new_order(i):
        r = c.post(f"{base}/orders/", {
            "email": f"bench{i}@example.org", "locale": "en", "sales_channel": "web",
            "payment_provider": "manual", "send_email": False,
            "positions": [{"item": item.pk}] * args.positions}, format="json")
        assert r.status_code == 201, r.content[:300]
        return r.data["code"]

    samples = {v: {"ms": [], "queries": []} for v in VARIANTS}
    first_body = {}
    i = 0

    def one_sample(v, i):
        # Each sample runs in its own savepoint that is rolled back, so every call starts from the
        # same database state (orders do not pile up in the quota over the run).
        res = {}
        try:
            with transaction.atomic():
                code = new_order(i)
                if PATCHED:
                    V._get_order_without_prefetch = V.get_object if v == "original" else PATCHED
                try:
                    with CaptureQueriesContext(connection) as ctx:
                        t0 = time.perf_counter()
                        res["r"] = c.post(f"{base}/orders/{code}/mark_paid/", body, format="json")
                        res["dt"] = (time.perf_counter() - t0) * 1000
                    res["q"] = len(ctx.captured_queries)
                finally:
                    if PATCHED:
                        V._get_order_without_prefetch = PATCHED
                raise Rollback()
        except Rollback:
            pass
        return res["r"], res["dt"], res["q"]

    for rnd in range(args.warmup + args.n):
        order_ = VARIANTS[:] if rnd % 2 == 0 else VARIANTS[::-1]
        for v in order_:
            i += 1
            r, dt, nq = one_sample(v, i)
            assert r.status_code == 200 and r.data["status"] == "p", r.content[:300]
            if rnd >= args.warmup:
                samples[v]["ms"].append(dt)
                samples[v]["queries"].append(nq)
            d = json.loads(json.dumps(r.data, default=str))
            for k in ("code", "datetime", "email", "last_modified", "expires", "secret", "url", "payment_date"):
                d.pop(k, None)
            for p in d.get("positions", []):
                for k in ("id", "order", "secret", "web_secret", "pseudonymization_id", "positionid"):
                    p.pop(k, None)
            for p in d.get("payments", []):
                for k in ("created", "payment_date", "payment_url", "local_id"):
                    p.pop(k, None)
            first_body.setdefault(v, d)
    return samples, first_body


with connection.cursor() as cur:
    db_version = connection.vendor
    try:
        cur.execute("SELECT version()")
        db_version = cur.fetchone()[0]
    except Exception:
        pass

import rest_framework  # noqa: E402

env = {
    "pretix": pretix.__version__, "commit": git_rev(), "python": platform.python_version(),
    "django": django.get_version(), "drf": rest_framework.VERSION, "db": db_version,
    "cpu": cpu_model(), "nproc": os.cpu_count(), "debug": settings.DEBUG,
    "n": args.n, "warmup": args.warmup, "positions": args.positions, "mail": args.mail, "seed": args.seed,
    "variants": VARIANTS,
}
print(json.dumps(env, indent=1))

with scopes_disabled():
    try:
        with transaction.atomic():
            samples, bodies = run()
            raise Rollback()
    except Rollback:
        pass

print(f"\n{'variant':9} {'n':>4} {'queries':>8} {'p50 ms':>8} {'p90 ms':>8} {'mean ms':>8} {'stdev':>7}")
for v in VARIANTS:
    ms, q = samples[v]["ms"], samples[v]["queries"]
    qs = sorted(set(q))
    print(f"{v:9} {len(ms):4} {'/'.join(map(str, qs)):>8} {statistics.median(ms):8.1f} "
          f"{sorted(ms)[int(.9 * len(ms))]:8.1f} {statistics.mean(ms):8.1f} {statistics.stdev(ms):7.1f}")
    with open(os.path.join(args.out, f"bench_mark_paid.{v}.json"), "w") as f:
        json.dump({"env": env, **samples[v]}, f)
if PATCHED:
    print("\nresponse bodies identical (volatile fields removed):", bodies["original"] == bodies["patched"])
