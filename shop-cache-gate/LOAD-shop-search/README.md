---
capacitylab: "load-folder/1"
application: "medusa shop behind nginx"
arazzo: "shop.arazzo.yaml"
openapi:
  kind: "none"
data:
  search: "data/search.csv"
secrets:
  - SHOP_PUBLISHABLE_KEY
---

Catalog traffic of a clothing shop: 45 % open a category and a random page of it, 25 % open a
product, 20 % search (through Medusa's search index, `POST /store/search`), 10 % put a product in a new cart. Categories and products come from the
shop's own answers, so the same scenario runs against any database. The publishable key is the
secret SHOP_PUBLISHABLE_KEY.
