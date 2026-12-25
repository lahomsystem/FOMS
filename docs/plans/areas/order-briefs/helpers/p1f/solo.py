"""python solo.py <장면파일> [묶음,..] : 옛 서버 하나에서만 돌려 장면마다 달라진 줄 수·보냄·못누름을 짧게 본다."""
import sys, importlib; sys.path.insert(0, "/tmp/order-p1f")
from tools.qa.before_after import compare_server, FixtureServer, changed_lines
from tools.qa.same_actions import play, scenes_of
m=importlib.import_module("tools.qa.behave."+sys.argv[1]); only=set(filter(None,(sys.argv[2] if len(sys.argv)>2 else "").split(",")))
runs=[r for r in m.RUNS if r.chosen(only)]
s=FixtureServer("orders",tree="/tmp/order-p1f",env={compare_server.CLOCK_ENV:"2026-12-16T14:00:00+09:00"}); s.start()
try:
    for r,rec in zip(runs,play(s,"2026-12-16T14:00:00+09:00",m.LOOK,runs)):
        print("=====",r.name,"본것",rec.saw_area,"장면",rec.count("### "),"못누름",len(rec.misses)); was=[]
        for n,l in scenes_of(rec.lines):
            body=[x for x in l if not x.startswith(("보냄","그림","기록","떠 있는","!!","주소=","알림"))]
            print("#",n[:80],"줄",len(body),"바뀜",sum(x.startswith(("+","-")) for x in changed_lines(was,body)));was=body
            for x in l:
                if x.startswith(("보냄","기록","떠 있는","!!","알림")): print("    ",x[:260])
finally: s.stop()
