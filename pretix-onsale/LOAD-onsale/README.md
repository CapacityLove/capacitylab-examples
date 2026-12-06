---
capacitylab: "load-folder/1"
application: "pretix arena-2026 on-sale"
arazzo: "onsale.arazzo.yaml"
openapi:
  kind: "none"
secrets:
  - PRETIX_API_TOKEN
---

The 10:00 on-sale of `arena-2026`: 50 % look at the product list, 15 % reserve two GA tickets
and leave, 35 % reserve two, order and pay. Reservations and orders go through pretix's REST API
with a team token (`event.orders:read` and `:write` only), the secret PRETIX_API_TOKEN, sent as
`Authorization: Token <token>`. Payment is pretix's `manual` provider, marked paid at once.
