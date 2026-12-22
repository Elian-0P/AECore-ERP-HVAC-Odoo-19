import pathlib, requests
ROOT = pathlib.Path(__file__).resolve().parent.parent
URL = "https://aecore-uat-ubp.southeastasia.cloudapp.azure.com"
def pw():
    for line in (ROOT / ".env").read_text().splitlines():
        if line.startswith("DEMO_PASSWORD="):
            return line.split("=", 1)[1].strip().strip('"').strip("'")
def dbs():
    r = requests.post(URL + "/web/database/list", json={"jsonrpc": "2.0", "params": {}}, timeout=20)
    return r.json().get("result")
class S:
    def __init__(self, login, db="aecore_demo"):
        self.s = requests.Session()
        r = self.s.post(URL + "/web/session/authenticate", json={"jsonrpc": "2.0", "params": {"db": db, "login": login, "password": pw()}}, timeout=20).json()
        assert r.get("result", {}).get("uid"), "login gagal untuk " + login
    def call(self, model, method, *args, **kw):
        r = self.s.post(URL + "/web/dataset/call_kw", json={"jsonrpc": "2.0", "params": {"model": model, "method": method, "args": list(args), "kwargs": kw}}, timeout=30).json()
        if "error" in r: raise RuntimeError(r["error"]["data"]["message"])
        return r["result"]
