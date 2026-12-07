import json, sys, urllib.request
BASE = None
def gql(query, variables=None, token=None, path="/metadata"):
    req = urllib.request.Request(BASE + path, data=json.dumps({"query": query, "variables": variables or {}}).encode(),
        headers={"content-type": "application/json", **({"authorization": "Bearer " + token} if token else {})})
    try:
        with urllib.request.urlopen(req, timeout=120) as r: out = json.load(r)
    except urllib.error.HTTPError as e: out = json.loads(e.read() or b"{}")
    if out.get("errors"): raise RuntimeError(json.dumps(out["errors"])[:600])
    if "data" not in out: raise RuntimeError(str(out)[:400])
    return out["data"]
