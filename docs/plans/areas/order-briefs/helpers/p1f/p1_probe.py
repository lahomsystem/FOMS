"""python p1_probe.py <목록> [-w] [--phone] : 옛 코드 서버 하나에 목록을 보내 상태와 답을 본다. -w 는 => 를 채운다. --pg 는 PostgreSQL."""
import re, sys, json
sys.path.insert(0, "/tmp/order-p1f")
from tools.qa.before_after import *
from tools.qa.before_after import settled_effects, header, PC_UA, PHONE_UA, Client, Visit, FixtureServer
path = sys.argv[1]; write = "-w" in sys.argv
wide = 260 if "-v" in sys.argv else 130
f = "/tmp/order-p1f/tools/qa/urls/" + path
raw = open(f, encoding="utf-8").read().split("\n")
clock = next((a[8:] for a in sys.argv if a.startswith("--clock=")), "2026-12-16T14:00:00+09:00")
pg = None
if "--pg" in sys.argv:
    from tools.qa.local_pg import TempPostgres
    pg = TempPostgres(); pg.__enter__()
server = FixtureServer("orders", tree="/tmp/order-p1f", env={compare_server.CLOCK_ENV: clock}, database_url=pg.url("old") if pg else None); server.start()
clients = {}; seen = 0; out = []
try:
    step = 0
    for line in raw:
        if not line.strip() or line.startswith("#"): out.append(line); continue
        v = Visit.parse(line); who = v.who or "admin"
        if who not in clients:
            clients[who] = Client(server.base_url, PHONE_UA if "--phone" in sys.argv else PC_UA)
            assert clients[who].login(*server.login_for(who)), who
        step += 1
        st, heads, body = clients[who].send(v, step)
        if "text/html" in header(heads, "Content-Type"):
            t = re.search(r"<title>(.*?)</title>", body, re.S)
            msg = "HTML %d %s" % (len(body), (t.group(1).strip() if t else body[:40]).replace("\n", " "))
        else:
            try: msg = json.dumps(json.loads(body), ensure_ascii=False)
            except Exception: msg = body[:200]
        if header(heads, "Location"): msg = "-> " + header(heads, "Location") + " " + (re.findall(r'"([^"]*)"\]', str([x for k, x in heads.items() if not k.isascii()])) or [""])[-1]
        eff = settled_effects(server, quiet=0.05) if v.method != "GET" else []
        new = eff[seen:] if len(eff) >= seen else eff; seen = max(seen, len(eff))
        flag = "" if v.expects(st) else " <<<"
        print(f"{st}{flag} {line[:150]}\n      {msg[:wide]}" + (f"  E{len(new)}" if new else ""), flush=True)
        if write:
            base = re.sub(r"\s*=>\s*\d+$", "", line)
            line = base if 200 <= st < 300 else f"{base} => {st}"
        out.append(line)
    print("EFFECTS"); 
    from collections import Counter
    for k, n in Counter(re.sub(r"\d+", "N", e)[:150] for e in settled_effects(server)).most_common(12): print("  ", n, k)
    print("EGRESS", sorted(set(server.egress_requests())))
finally:
    server.stop()
    if pg: pg.__exit__(None, None, None)
if write: open(f, "w", encoding="utf-8").write("\n".join(out))
