# Twenty CRM: a sign-in on every session

Case study: https://capacitylab.dev/docs/cases/saas-login.md

- `LOAD/`: the workload. Every iteration signs in (two GraphQL mutations on `/metadata`, the
  workspace picked by the user's `origin`), then does one REST action. `data/users.csv` holds 125
  test users across five tenants; their shared password is the secret `CRM_TEST_PASSWORD`.
- `stand/`: fly.io configs for Twenty v2.68.1 (app + worker), Postgres 16 and Redis 7, and
  `seed/seed.py`, which creates the tenants, users and data through Twenty's own API.
- `runs/`: the CLI output of every run in the case, with links to the live reports.

The app suffix is replaced with `xxxxxx`.
