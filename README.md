# CapacityLab examples

Real `LOAD/` folders from the [CapacityLab](https://capacitylab.dev) case studies, with the stand they ran against and the CLI output of every run. Use them to see what a working `LOAD/` looks like for a given kind of application, then write your own with `capacitylab-load init` ([llms.txt](https://capacitylab.dev/llms.txt), [load-format.md](https://capacitylab.dev/docs/load-format.md)).

| Folder | Application | What it shows | Case study |
|---|---|---|---|
| [pretix-onsale/](pretix-onsale/) | pretix 2026.8 ticket shop (Django, Celery, Postgres, Redis) | a naive one-URL test vs a real on-sale funnel: reserve → order → pay with a REST token secret, `uuid` and `template` inputs, body checks where the app answers `200` on failure | [pretix-onsale.md](https://capacitylab.dev/docs/cases/pretix-onsale.md) |
| [shop-cache-gate/](shop-cache-gate/) | Medusa 2.21 store API behind an nginx cache (Node, Postgres, Redis) | a test that only measured the cache, a catalog mix with `pick` from the shop's own answers, small vs production-sized data, and a `release` profile with `gate: true` | [shop-cache-gate.md](https://capacitylab.dev/docs/cases/shop-cache-gate.md) |
| [saas-login/](saas-login/) | Twenty v2.68 CRM, five tenants (NestJS, Postgres, Redis) | a sign-in on every iteration from a CSV of 125 test users with one secret password, `origin` per tenant, a CPU limit with 0 % errors, and three identical runs to see the noise | [saas-login.md](https://capacitylab.dev/docs/cases/saas-login.md) |

Each folder has:

- `LOAD-*/` (or `LOAD/`): the scenarios exactly as run, except `arazzo: "1.1.0"` (they ran as 1.0.1; both pass `capacitylab-load check`). Secrets are referenced by name only.
- `stand/`: the fly.io configs, nginx configs, seed and reset scripts of the test stand. App names end in a placeholder (`xxxxxx`, `yyyyyy`); passwords were read from a local `.secrets/` folder that is not here. The stands are destroyed.
- `runs/`: the CLI output of each run, in order. Every `Report:` link opens the live report.

These are measurements of one small configuration each, not benchmarks of pretix, Medusa or Twenty.
