---
capacitylab: "load-folder/1"
application: "pretix arena-2026 widget"
arazzo: "widget.arazzo.yaml"
openapi:
  kind: "none"
secrets: []
---

The naive test: every iteration reads the public product list of the hot event `arena-2026`
(`GET /capacitylab-live/arena-2026/widget/product_list`). This is the test that looks green.
