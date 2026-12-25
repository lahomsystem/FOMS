"""옛 코드와 새 코드에 같은 화면을 번갈아 요청해 걸린 시간을 견준다. 사용: speed.py <나무> <pg|sqlite> <번수>"""
import argparse, statistics, sys, time
sys.path.insert(0, "/home/user/FOMS")
from tools.qa import before_after as ba
tree, db, rounds = sys.argv[1], sys.argv[2], int(sys.argv[3])
ALL = "dayoff,ship_setup,ship_recommend,ship_assign,ship_board"
args = argparse.Namespace(old=tree, new=tree, data="shipment", db=db, clock="2026-12-16T14:00:00+09:00",
                          new_env=["FOMS_NEW_AREAS=" + ALL], must_run=[])
SPOTS = [("PC 온 화면", ba.PC_UA, "/erp/shipment", 0), ("PC 조각", ba.PC_UA, "/erp/shipment", 1),
         ("PC 다른 날 조각", ba.PC_UA, "/erp/shipment?date=2026-12-17", 1),
         ("휴대폰 온 화면", ba.PHONE_UA, "/erp/shipment", 0), ("휴대폰 조각", ba.PHONE_UA, "/erp/shipment", 1),
         ("설정 온 화면", ba.PC_UA, "/erp/shipment-settings", 0), ("설정 조각", ba.PC_UA, "/erp/shipment-settings", 1)]
with ba.running_pair(args) as servers:
    who = {}
    for ua in (ba.PC_UA, ba.PHONE_UA):
        who[ua] = [ba.Client(s.base_url, ua) for s in servers]
        for c, s in zip(who[ua], servers):
            assert c.login(*s.login_for("admin"))
    took = {name: ([], []) for name, *_ in SPOTS}
    for turn in range(rounds + 3):
        for name, ua, path, piece in SPOTS:
            visit = ba.Visit(path, path)
            visit = visit.as_fragment() if piece else visit
            for side in ((0, 1) if turn % 2 else (1, 0)):
                t = time.perf_counter()
                status, _h, body = who[ua][side].send(visit, step=turn)
                spent = (time.perf_counter() - t) * 1000
                assert status == 200, (name, side, status, body[:200])
                if turn >= 3:
                    took[name][side].append(spent)
p95 = lambda xs: sorted(xs)[int(len(xs) * .95)]
for name, (old, new) in took.items():
    a, b, c, d = statistics.median(old), statistics.median(new), p95(old), p95(new)
    print(f"{name:<14} 가운데 {a:6.1f} -> {b:6.1f}ms ({(b/a-1)*100:+.1f}%)  p95 {c:6.1f} -> {d:6.1f}ms ({(d/c-1)*100:+.1f}%)")
