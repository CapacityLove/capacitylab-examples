import sys, os, json, random, urllib.request, csv, concurrent.futures as cf
sys.path.insert(0, os.path.dirname(__file__)); import gql as g
g.BASE = "https://clab-crm-xxxxxx.fly.dev"; DOM = "clab-crm-xxxxxx.fly.dev"
PW = open(".secrets/user-password").read().strip()
N_WS, USERS = int(os.environ.get("N_WS", 20)), int(os.environ.get("USERS", 25))
random.seed(7)
def rest(tok, path, body):
    r = urllib.request.Request(g.BASE + path, data=json.dumps(body).encode(), headers={"content-type": "application/json", "authorization": "Bearer " + tok})
    for _ in range(3):
        try:
            with urllib.request.urlopen(r, timeout=120) as x: return json.load(x)
        except urllib.error.HTTPError as e: err = e.read()[:300]
        except Exception as e: err = str(e)
    raise RuntimeError(err)
def ids(out):
    d = out.get("data", {}); v = next(iter(d.values())) if d else []
    return [x["id"] for x in v]
def mkws(i):
    sub = f"acme{i:02d}" if i else os.environ.get("BIGSUB","bigco"); origin = f"https://{sub}.{DOM}"; owner = f"owner@{sub}.example.com"
    t = g.gql("mutation($e:String!,$p:String!){signUp(email:$e,password:$p){tokens{accessOrWorkspaceAgnosticToken{token}}}}", {"e": owner, "p": PW})["signUp"]["tokens"]["accessOrWorkspaceAgnosticToken"]["token"]
    w = g.gql("mutation($i:SignUpInNewWorkspaceInput!){signUpInNewWorkspace(input:$i){loginToken{token} workspace{id}}}", {"i": {"displayName": sub, "subdomain": sub}}, token=t)["signUpInNewWorkspace"]
    at = g.gql("mutation($t:String!,$o:String!){getAuthTokensFromLoginToken(loginToken:$t,origin:$o){tokens{accessOrWorkspaceAgnosticToken{token}}}}", {"t": w["loginToken"]["token"], "o": origin})["getAuthTokensFromLoginToken"]["tokens"]["accessOrWorkspaceAgnosticToken"]["token"]
    a = g.gql("mutation($d:ActivateWorkspaceInput!){activateWorkspace(data:$d){inviteHash}}", {"d": {"displayName": sub}}, token=at)["activateWorkspace"]
    rows = [(owner, origin, sub)]
    for u in range(1, USERS):
        e = f"user{u:02d}@{sub}.example.com"
        g.gql("mutation($e:String!,$p:String!,$h:String!,$w:UUID!){signUpInWorkspace(email:$e,password:$p,workspaceInviteHash:$h,workspaceId:$w){loginToken{token}}}", {"e": e, "p": PW, "h": a["inviteHash"], "w": w["workspace"]["id"]})
        rows.append((e, origin, sub))
    nc, npp, no = json.loads(os.environ.get("BIG","[20000,50000,10000]")) if i == 0 else (300, 800, 150)
    comp = []
    for k in range(0, nc, 100):
        comp += ids(rest(at, "/rest/batch/companies", [{"name": f"{sub} Co {k+j}", "domainName": {"primaryLinkUrl": f"https://c{k+j}.{sub}.example.com"}} for j in range(min(100, nc - k))]))
    for k in range(0, npp, 100):
        rest(at, "/rest/batch/people", [{"name": {"firstName": f"P{k+j}", "lastName": sub}, "emails": {"primaryEmail": f"p{k+j}@{sub}.example.com"}, "companyId": random.choice(comp)} for j in range(min(100, npp - k))])
    for k in range(0, no, 100):
        rest(at, "/rest/batch/opportunities", [{"name": f"Deal {k+j}", "amount": {"amountMicros": random.randint(1, 500) * 1000000000, "currencyCode": "USD"}, "stage": random.choice(["NEW", "SCREENING", "MEETING", "PROPOSAL", "CUSTOMER"]), "companyId": random.choice(comp)} for j in range(min(100, no - k))])
    print(sub, "ok", len(comp), flush=True); return rows
with cf.ThreadPoolExecutor(5) as ex: res = list(ex.map(mkws, range(N_WS)))
with open("users.csv", "w", newline="") as f:
    w = csv.writer(f); w.writerow(["email", "origin", "tenant"]); [w.writerow(r) for rs in res for r in rs]
print("done", sum(map(len, res)))
