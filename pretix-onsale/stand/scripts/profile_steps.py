"""In-process profile of the on-sale chain (widget -> reserve -> order -> mark_paid -> view).

Runs inside the pretix web machine through Django's full middleware stack (APIClient),
without nginx/gunicorn, so the numbers are pure application cost per request.

  python3 /pretix/profile_steps.py [N] [pay_body]   # pay_body: default | nomail
Prints per-step wall time, SQL count/time, repeated query shapes and a cProfile summary.
"""
import cProfile
import collections
import io
import json
import os
import pstats
import re
import statistics
import sys
import time
import uuid

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "production_settings")
sys.path.insert(0, "/pretix/src")
import django  # noqa: E402

django.setup()

from django.db import connection  # noqa: E402
from django.test.utils import CaptureQueriesContext  # noqa: E402
from rest_framework.test import APIClient  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
PAY = sys.argv[2] if len(sys.argv) > 2 else "default"
WARM = 5
HOST = os.environ.get("PROFILE_HOST", "clab-pretix-yyyyyy.fly.dev")
TOKEN = os.environ["CAPACITYLAB_SEED_API_TOKEN"]
A = "/api/v1/organizers/capacitylab-live/events/arena-2026"

c = APIClient(SERVER_NAME=HOST, HTTP_HOST=HOST)
auth = {"HTTP_AUTHORIZATION": "Token " + TOKEN}


def shape(sql):
    s = re.sub(r"'[^']*'", "?", sql)
    s = re.sub(r"\b\d+(\.\d+)?\b", "?", s)
    s = re.sub(r"\(\?(, \?)+\)", "(?...)", s)
    return s[:220]


def chain():
    u = uuid.uuid4().hex[:16]
    cart = f"clab-{u}@api"
    yield "widget", lambda: c.get("/capacitylab-live/arena-2026/widget/product_list", secure=True)
    yield "reserve", lambda: c.post(f"{A}/cartpositions/bulk_create/", [
        {"item": 134, "price": "69.00", "cart_id": cart}] * 2, format="json", secure=True, **auth)
    box = {}

    def order():
        r = c.post(f"{A}/orders/", {
            "email": f"fan-{u}@example.org", "locale": "en", "sales_channel": "web",
            "payment_provider": "manual", "send_email": False, "consume_carts": [cart],
            "positions": [{"item": 134}, {"item": 134}]}, format="json", secure=True, **auth)
        box["code"] = r.json()["code"]
        return r
    yield "order", order
    body = {"send_email": False} if PAY == "nomail" else None
    yield "pay", lambda: c.post(f"{A}/orders/{box['code']}/mark_paid/", body, format="json", secure=True, **auth)
    yield "view", lambda: c.get(f"{A}/orders/{box['code']}/", secure=True, **auth)


OK = {"widget": 200, "reserve": 200, "order": 201, "pay": 200, "view": 200}
wall = collections.defaultdict(list)
nq = collections.defaultdict(list)
qt = collections.defaultdict(list)
shapes = collections.defaultdict(collections.Counter)
prof = {s: cProfile.Profile() for s in OK}

for i in range(WARM + N):
    for step, fn in chain():
        measure = i >= WARM
        with CaptureQueriesContext(connection) as ctx:
            if measure:
                prof[step].enable()
            t0 = time.perf_counter()
            r = fn()
            dt = time.perf_counter() - t0
            if measure:
                prof[step].disable()
        if r.status_code != OK[step]:
            print("FAIL", step, r.status_code, r.content[:300])
            sys.exit(1)
        if step == "reserve" and not all(x["success"] for x in r.json()["results"]):
            print("FAIL reserve", r.content[:300])
            sys.exit(1)
        if measure:
            wall[step].append(dt * 1000)
            nq[step].append(len(ctx.captured_queries))
            qt[step].append(sum(float(q["time"]) for q in ctx.captured_queries) * 1000)
            for q in ctx.captured_queries:
                shapes[step][shape(q["sql"])] += 1


def p(xs, q):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(q * len(xs)))]


print(f"N={N} pay={PAY}")
print(f"{'step':8} {'p50ms':>7} {'p90ms':>7} {'queries':>8} {'sql_ms':>7}")
for s in OK:
    print(f"{s:8} {statistics.median(wall[s]):7.1f} {p(wall[s], .9):7.1f} "
          f"{statistics.median(nq[s]):8.0f} {statistics.median(qt[s]):7.1f}")

for s in OK:
    print(f"\n=== {s}: repeated query shapes per request (count/N >= 2) ===")
    for sh, cnt in shapes[s].most_common(12):
        if cnt / N >= 2:
            print(f"  {cnt / N:5.1f}x  {sh}")
    out = io.StringIO()
    st = pstats.Stats(prof[s], stream=out)
    st.sort_stats("cumulative").print_stats(r"pretix|django_scopes|rest_framework|celery|kombu|redis|jinja|django/template", 30)
    print(f"\n=== {s}: cProfile cumulative (per {N} requests) ===")
    print("\n".join(out.getvalue().splitlines()[-34:]))

json.dump({s: {"wall": wall[s], "queries": nq[s], "sql_ms": qt[s]} for s in OK},
          open(f"/tmp/profile-{PAY}.json", "w"))
