---
capacitylab: "load-folder/1"
application: "medusa shop behind nginx"
arazzo: "naive.arazzo.yaml"
openapi:
  kind: "none"
secrets:
  - SHOP_PUBLISHABLE_KEY
---

The naive test: the home page product list, the category menu and one product list, the same
URLs every iteration. The store API needs the publishable key header, kept as a secret.
