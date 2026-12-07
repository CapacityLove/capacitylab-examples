---
capacitylab: "load-folder/1"
application: "Twenty CRM, multi-tenant, one workspace per customer"
arazzo: "crm.arazzo.yaml"
openapi:
  kind: "none"
data:
  users: "data/users.csv"
secrets:
  - CRM_TEST_PASSWORD
---

A B2B CRM where every customer company is its own workspace. Each iteration is one user
session: sign in (two GraphQL mutations on `/metadata`, the workspace picked by the `origin`
from the user's row), then one action through the REST API: 40 % open the dashboard lists,
30 % open a company with its people, 15 % search people by email, 15 % create a deal.
`data/users.csv` holds the load-test users (email, workspace origin, tenant); all share the
password in the secret CRM_TEST_PASSWORD. One tenant, `bigco`, has 100 times more data.
