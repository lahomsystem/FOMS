"""python old_old.py <구역> [api|screens|behave|all] [--only 꼴,꼴]: 스위치 없이 옛 코드 둘을 맞세운다."""
import argparse, sys, dataclasses, time
from pathlib import Path
sys.path.insert(0, "/tmp/order-p1f")
from tools.qa import compare_area as c
from tools.qa.area_profiles import profile_of
a = argparse.ArgumentParser(); a.add_argument("area"); a.add_argument("kind", nargs="?", default="all"); a.add_argument("--only", default="")
a = a.parse_args()
work = c.chosen(c.jobs(a.area, profile_of(a.area)), a.kind, a.only)
def bare(job):
    text = job.command
    for words in (f"--new-env FOMS_NEW_AREAS={a.area}", f"--must-run foms/areas/{a.area}"):
        assert words in text, text
        text = text.replace(words, "")
    return dataclasses.replace(job, command=text)
out = Path("/tmp/order-p1f-out") / a.area; out.mkdir(parents=True, exist_ok=True)
t = time.time()
v = c.compare([bare(j) for j in work], lambda job: c.run_here(job, Path("/tmp/order-p1f"), out), 1)
print("판정", v, round(time.time() - t), "초")
sys.exit(0 if v and all(x == c.SAME for x in v) else 1)
