"""
Deterministic CapacityLab tickets demo profile for pretix (organizer `capacitylab-live`).

Run inside the pretix container (see seed/run.sh):
    sh /pretix/seed/run.sh            # setup + events + historical orders (resumable)

Phases (each idempotent):
  1. admin password (from CAPACITYLAB_ADMIN_PASSWORD), organizer, teams, API token
     (from CAPACITYLAB_SEED_API_TOKEN; the value is never printed);
  2. 40 regular events + the hot event `arena-2026`, items and quotas;
  3. ~60,000 historical paid orders (~2.2 positions each) on the regular events,
     bulk-inserted per event; an event that already has orders is skipped.

Everything random comes from mulberry32 with seed 20261001 (per event: seed + event index),
so ids, codes, secrets and prices are the same on every fresh database.
"""
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import django

django.setup()

from django.db import connection, transaction  # noqa: E402
from django_scopes import scopes_disabled  # noqa: E402
from i18nfield.strings import LazyI18nString  # noqa: E402

from pretix.base.models import (  # noqa: E402
    Event, Item, Order, OrderPayment, OrderPosition, Organizer, Quota, Team,
    TeamAPIToken, User,
)

SEED = 20261001
ORGANIZER_SLUG = "capacitylab-live"
TOTAL_ORDERS = int(os.environ.get("DEMO_ORDER_COUNT", "60000"))
PRESALE_START = datetime(2025, 10, 1, 8, 0, tzinfo=timezone.utc)
HISTORY_END = datetime(2026, 9, 30, 18, 0, tzinfo=timezone.utc)
SEASON_START = datetime(2026, 10, 16, 18, 0, tzinfo=timezone.utc)
SEASON_DAYS = 250
PLUGINS = [
    "pretix.plugins.sendmail", "pretix.plugins.statistics", "pretix.plugins.checkinlists",
    "pretix.plugins.banktransfer", "pretix.plugins.ticketoutputpdf",
]
CODE_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ379"  # pretix order-code alphabet
PSEUDO_CHARS = "ABCDEFGHJKLMNPQRSTUVWXYZ3789"
SECRET_CHARS = "abcdefghijklmnopqrstuvwxyz0123456789"


def mulberry32(a):
    a &= 0xFFFFFFFF

    def nxt():
        nonlocal a
        a = (a + 0x6D2B79F5) & 0xFFFFFFFF
        t = a
        t = ((t ^ (t >> 15)) * (t | 1)) & 0xFFFFFFFF
        t ^= (t + (((t ^ (t >> 7)) * (t | 61)) & 0xFFFFFFFF)) & 0xFFFFFFFF
        return ((t ^ (t >> 14)) & 0xFFFFFFFF) / 4294967296.0

    return nxt


def rint(r, lo, hi):
    return lo + int(r() * (hi - lo + 1))


def rstr(r, chars, n):
    return "".join(chars[int(r() * len(chars))] for _ in range(n))


def enc(n, chars, width):
    out = []
    for _ in range(width):
        n, d = divmod(n, len(chars))
        out.append(chars[d])
    return "".join(reversed(out))


def log(*a):
    print(time.strftime("%H:%M:%S"), *a, flush=True)


# ---------------------------------------------------------------------------------------------
# Event catalogue (pure function of the seed)
# ---------------------------------------------------------------------------------------------
ARTISTS = [
    "Nordlicht", "Velvet Static", "The Paper Kites Tribute", "Kaskade Nine", "Mira Holt", "Low Orbit",
    "Brass Republic", "Solenne", "Deep Harbour", "Neon Pilgrims", "Aster & Vine", "Jonas Reil Trio",
    "Fjord Echo", "Glasshouse", "Ruby Tides", "The Midnight Ferry", "Ola Brenner", "Signal Fire",
    "Copper Sky", "Wildflower Radio", "Hollow Pines", "Marit Solberg", "Electric Rowan", "Dune Choir",
]
PLAYS = [
    "Hamlet", "The Seagull", "A Doll's House", "Cabaret", "The Threepenny Opera", "Macbeth",
    "Death of a Salesman", "The Glass Menagerie", "Faust", "Peer Gynt",
]
LARGE = [
    ("openair", "Summer Open Air", 30000), ("arena", "Winter Arena Night", 14000),
    ("stadium", "Stadium Tour", 34000), ("festival", "Harbour Festival", 25000),
    ("arena", "Rock Classics Arena", 12000), ("openair", "Lakeside Open Air", 20000),
    ("arena", "Pop Gala Arena", 15000), ("festival", "City Beats Festival", 18000),
]


def catalogue():
    """40 regular events: 22 club, 10 theatre, 8 large. Returns list of dicts."""
    r = mulberry32(SEED)
    events = []
    kinds = ["club"] * 22 + ["theatre"] * 10 + ["large"] * 8
    # interleave deterministically so dates of all kinds spread over the season
    order = sorted(range(40), key=lambda i: (i * 17) % 40)
    ci = ti = li = 0
    for n, k in enumerate(order):
        idx = n + 1
        kind = kinds[k]
        day = int(SEASON_DAYS * n / 40) + rint(r, 0, 4)
        date_from = SEASON_START + timedelta(days=day, hours=rint(r, 0, 2))
        if kind == "club":
            cap = rint(r, 6, 30) * 50  # 300..1500
            name = f"{ARTISTS[ci % len(ARTISTS)]} — Club Show"
            slug = f"club-{idx:02d}"
            ci += 1
            ga = int(cap * 0.9 / 10) * 10
            vip = cap - ga
            base = rint(r, 18, 45)
            items = [("General admission", base, "GA"), ("Reduced (students)", round(base * 0.7), "GA")]
            quotas = [("GA", ga)]
            if r() < 0.6:
                items.append(("VIP & meet-and-greet", base * 3, "VIP"))
                quotas.append(("VIP", vip))
            else:
                quotas[0] = ("GA", cap)
            if r() < 0.4:
                items.append(("Early entry", base + 10, "GA"))
            location = "Club Kesselhaus"
        elif kind == "theatre":
            cap = 800
            name = f"{PLAYS[ti % len(PLAYS)]}"
            slug = f"theatre-{idx:02d}"
            ti += 1
            base = rint(r, 35, 70)
            items = [("Parquet", base + 20, "Parquet"), ("Balcony", base, "Balcony"),
                     ("Reduced balcony", round(base * 0.6), "Balcony")]
            quotas = [("Parquet", 420), ("Balcony", 300)]
            if r() < 0.5:
                items.append(("Box", base * 2 + 40, "Box"))
                quotas.append(("Box", 80))
            else:
                quotas[0] = ("Parquet", 500)
            location = "Stadttheater, Grosses Haus"
        else:
            code, title, cap = LARGE[li]
            name = title
            slug = f"{code}-{idx:02d}"
            li += 1
            base = rint(r, 49, 89)
            ga = int(cap * 0.6)
            seated = int(cap * 0.37)
            vip = cap - ga - seated
            items = [("GA standing", base, "GA"), ("Seated", base + 30, "Seated"),
                     ("VIP", base * 3, "VIP"), ("Reduced standing", round(base * 0.75), "GA")]
            quotas = [("GA", ga), ("Seated", seated), ("VIP", vip)]
            location = "Messe Arena" if code == "arena" else "Festwiese"
        fill = 0.45 + r() * 0.45
        events.append(dict(idx=idx, kind=kind, slug=slug, name=name, date_from=date_from, cap=cap,
                           items=items, quotas=quotas, fill=fill, location=location))
    return events


HOT = dict(
    slug="arena-2026", name="Arena 2026 — Season Finale", location="Messe Arena",
    date_from=datetime(2026, 12, 12, 18, 30, tzinfo=timezone.utc),
    presale_start=datetime(2026, 9, 30, 12, 0, tzinfo=timezone.utc),
    items=[("GA standing", 69, "GA standing"), ("Cat 1", 129, "Cat 1"), ("Cat 2", 99, "Cat 2"),
           ("Cat 3", 79, "Cat 3"), ("VIP", 249, "VIP")],
    quotas=[("GA standing", 8000), ("Cat 1", 2000), ("Cat 2", 2500), ("Cat 3", 2000), ("VIP", 500)],
)


# ---------------------------------------------------------------------------------------------
# Phase 1: organizer, teams, token
# ---------------------------------------------------------------------------------------------
def setup_organizer():
    org, created = Organizer.objects.get_or_create(slug=ORGANIZER_SLUG, defaults={"name": "CapacityLab Live"})
    log("organizer", org.slug, "created" if created else "exists")
    org.settings.event_list_type = "list"
    org.settings.locales = ["en"]
    org.settings.locale = "en"

    pw = os.environ.get("CAPACITYLAB_ADMIN_PASSWORD")
    admin = User.objects.filter(email="admin@localhost").first()
    if admin and pw:
        admin.set_password(pw)
        admin.save()
        log("admin@localhost password set from CAPACITYLAB_ADMIN_PASSWORD")
    elif admin:
        log("WARNING: admin@localhost keeps its default password (CAPACITYLAB_ADMIN_PASSWORD not set)")

    admins, _ = Team.objects.get_or_create(organizer=org, name="Administrators", defaults=dict(
        all_events=True, all_event_permissions=True, all_organizer_permissions=True))
    if admin:
        admins.members.add(admin)

    api, _ = Team.objects.get_or_create(organizer=org, name="CapacityLab harness", defaults=dict(
        all_events=True, all_event_permissions=False, all_organizer_permissions=False,
        limit_event_permissions={"event.orders:read": True, "event.orders:write": True},
        limit_organizer_permissions={}))
    token = os.environ.get("CAPACITYLAB_SEED_API_TOKEN", "")
    if token:
        t = TeamAPIToken.objects.filter(team=api, name="capacitylab-harness").first()
        if t is None:
            TeamAPIToken.objects.create(team=api, name="capacitylab-harness", token=token, active=True)
            log("API token created on team", repr(api.name))
        elif t.token != token:
            t.token = token
            t.active = True
            t.save()
            log("API token updated on team", repr(api.name))
        else:
            log("API token present on team", repr(api.name))
    else:
        log("WARNING: CAPACITYLAB_SEED_API_TOKEN not set, no token created")
    return org


# ---------------------------------------------------------------------------------------------
# Phase 2: events, items, quotas
# ---------------------------------------------------------------------------------------------
def make_event(org, spec, presale_start):
    ev = Event.objects.filter(organizer=org, slug=spec["slug"]).first()
    if ev:
        return ev, False
    with transaction.atomic():
        ev = Event.objects.create(
            organizer=org, slug=spec["slug"], name=LazyI18nString({"en": spec["name"]}), currency="EUR",
            date_from=spec["date_from"], date_to=spec["date_from"] + timedelta(hours=3),
            date_admission=spec["date_from"] - timedelta(hours=1),
            presale_start=presale_start, presale_end=spec["date_from"],
            location=LazyI18nString({"en": spec["location"]}), live=True, is_public=True,
        )
        ev.set_defaults()
        ev.set_active_plugins(PLUGINS)
        ev.save(update_fields=["plugins"])
        s = ev.settings
        s.timezone = "Europe/Berlin"
        s.locales = ["en"]
        s.locale = "en"
        s.max_items_per_order = 4 if spec["slug"] == HOT["slug"] else 10
        s.reservation_time = 15 if spec["slug"] == HOT["slug"] else 30
        s.payment_term_days = 3
        s.show_quota_left = True
        s.attendee_names_asked = False
        s.invoice_address_asked = False
        s.payment_banktransfer__enabled = True
        s.payment_banktransfer_bank_details_type = "other"
        s.payment_banktransfer_bank_details = LazyI18nString({"en": "CapacityLab demo: no real payment is taken."})
        items = {}
        for pos, (iname, price, qname) in enumerate(spec["items"]):
            items[iname] = Item.objects.create(
                event=ev, name=LazyI18nString({"en": iname}), default_price=Decimal(price), admission=True,
                active=True, position=pos, max_per_order=4 if spec["slug"] == HOT["slug"] else None,
            )
        for qname, size in spec["quotas"]:
            q = Quota.objects.create(event=ev, name=qname, size=size)
            q.items.set([items[i] for (i, _, qn) in spec["items"] if qn == qname])
    return ev, True


def setup_events(org, cat):
    n_new = 0
    for spec in cat:
        _, created = make_event(org, spec, PRESALE_START)
        n_new += created
    _, created = make_event(org, HOT, HOT["presale_start"])
    n_new += created
    log(f"events: {len(cat) + 1} total, {n_new} created")


# ---------------------------------------------------------------------------------------------
# Phase 3: historical paid orders
# ---------------------------------------------------------------------------------------------
QTY_WEIGHTS = [(1, 0.28), (2, 0.40), (3, 0.18), (4, 0.14)]  # mean 2.18


def draw_qty(r):
    x = r()
    acc = 0.0
    for q, w in QTY_WEIGHTS:
        acc += w
        if x < acc:
            return q
    return 4


def order_plan(cat):
    weights = [e["cap"] * e["fill"] for e in cat]
    total = sum(weights)
    counts = [int(TOTAL_ORDERS * w / total) for w in weights]
    counts[-1] += TOTAL_ORDERS - sum(counts)
    offsets, acc = [], 0
    for c in counts:
        offsets.append(acc)
        acc += c
    return counts, offsets


def seed_orders(org, cat):
    counts, offsets = order_plan(cat)
    web = org.sales_channels.get(identifier="web")
    span = (HISTORY_END - PRESALE_START).total_seconds()
    pos_global = sum(1 for _ in [])  # positions are numbered per event block below
    t0 = time.time()
    done_orders = 0
    for spec, n_orders, off in zip(cat, counts, offsets):
        ev = Event.objects.get(organizer=org, slug=spec["slug"])
        if Order.objects.filter(event=ev).exists():
            log(f"{spec['slug']}: has orders, skipped")
            continue
        r = mulberry32(SEED + 1000 + spec["idx"])
        items = {i.name.localize("en"): i for i in ev.items.all()}
        quota_left = {qn: size for qn, size in spec["quotas"]}
        item_specs = [(items[iname], Decimal(price), qn) for (iname, price, qn) in spec["items"]]
        orders, positions, payments = [], [], []
        for k in range(n_orders):
            gi = off + k  # global order index
            qty = draw_qty(r)
            # pick an item weighted by its quota size, fall back to any item with room
            cand = [(it, pr, qn) for (it, pr, qn) in item_specs if quota_left[qn] >= qty]
            if not cand:
                qty = 1
                cand = [(it, pr, qn) for (it, pr, qn) in item_specs if quota_left[qn] >= 1]
                if not cand:
                    break
            tw = sum(quota_left[qn] for (_, _, qn) in cand)
            x = r() * tw
            for it, pr, qn in cand:
                x -= quota_left[qn]
                if x <= 0:
                    break
            quota_left[qn] -= qty
            dt = PRESALE_START + timedelta(seconds=int(r() * span))
            total = pr * qty
            o = Order(
                organizer=org, event=ev, code=enc(gi, CODE_CHARS, 5), status=Order.STATUS_PAID,
                email=f"fan{gi:06d}@example.org", locale="en", datetime=dt, expires=dt + timedelta(days=3),
                total=total, sales_channel=web, secret=rstr(r, SECRET_CHARS, 16),
                internal_secret=rstr(r, SECRET_CHARS, 16), meta_info="{}", api_meta={"seed": "history"},
            )
            o._seed = (it, pr, qty, dt, gi)
            orders.append(o)
        with transaction.atomic():
            Order.objects.bulk_create(orders, batch_size=2000)
            pn = 0
            for o in orders:
                it, pr, qty, dt, gi = o._seed
                for p in range(qty):
                    positions.append(OrderPosition(
                        organizer=org, order=o, item=it, price=pr, positionid=p + 1, tax_rate=Decimal("0"),
                        tax_value=Decimal("0.00"), attendee_name_parts={}, attendee_name_cached=None,
                        secret=rstr(r, SECRET_CHARS, 32), web_secret=rstr(r, SECRET_CHARS, 16),
                        pseudonymization_id="S" + enc(gi * 4 + p, PSEUDO_CHARS, 9),
                    ))
                    pn += 1
                payments.append(OrderPayment(
                    order=o, local_id=1, state=OrderPayment.PAYMENT_STATE_CONFIRMED, amount=o.total,
                    created=dt, payment_date=dt + timedelta(hours=rint(r, 1, 48)), provider="banktransfer",
                    info="{}",
                ))
            OrderPosition.all.bulk_create(positions, batch_size=5000)
            OrderPayment.objects.bulk_create(payments, batch_size=5000)
            # bulk_create bypasses save(): stamp created/modified to the order time for realism
            with connection.cursor() as c:
                c.execute("UPDATE pretixbase_order SET last_modified = datetime WHERE event_id = %s", [ev.pk])
        done_orders += len(orders)
        rate = done_orders / max(time.time() - t0, 0.001)
        log(f"{spec['slug']}: {len(orders)} orders, {len(positions)} positions "
            f"(cap {spec['cap']}, left {quota_left}) — {rate:.0f} orders/s")
    log(f"orders phase done in {time.time() - t0:.1f}s")


def counts(org):
    c = dict(
        events=Event.objects.filter(organizer=org).count(),
        items=Item.objects.filter(event__organizer=org).count(),
        quotas=Quota.objects.filter(event__organizer=org).count(),
        orders=Order.objects.filter(event__organizer=org).count(),
        paid_orders=Order.objects.filter(event__organizer=org, status="p").count(),
        positions=OrderPosition.all.filter(order__event__organizer=org).count(),
        arena_orders=Order.objects.filter(event__organizer=org, event__slug="arena-2026").count(),
    )
    with connection.cursor() as cur:
        cur.execute("SELECT pg_size_pretty(pg_database_size(current_database()))")
        c["db_size"] = cur.fetchone()[0]
    log("counts", c)


if __name__ == "__main__":
    phases = sys.argv[1:] or ["setup", "events", "orders", "counts"]
    with scopes_disabled():
        org = setup_organizer() if "setup" in phases else Organizer.objects.get(slug=ORGANIZER_SLUG)
        cat = catalogue()
        if "plan" in phases:
            cnt, _ = order_plan(cat)
            for e, n in zip(cat, cnt):
                print(e["slug"], e["cap"], round(e["fill"], 2), n, round(n * 2.18 / e["cap"], 2))
            print("capacity", sum(e["cap"] for e in cat))
        if "events" in phases:
            setup_events(org, cat)
        if "orders" in phases:
            seed_orders(org, cat)
        if "counts" in phases:
            counts(org)
