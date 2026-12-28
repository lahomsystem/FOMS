"""구역 시험을 옛 코드로 한 번, 새 코드로 한 번 돌린다. 새 코드는 구역 스위치를 켠 것과 같다.

    python -X utf8 tools/qa/area_tests.py settlement completion

GitHub 에서(PostgreSQL 이 드는 시험까지):
    python -X utf8 tools/qa/remote_run/run.py area-tests . --pg -- "python -X utf8 tools/qa/area_tests.py settlement completion"

시험 목록은 `tools/qa/test_lists/<구역>.txt` 다. 한 줄에 하나, * 를 쓸 수 있고 # 은 설명글이다. 아무것도 안 걸리는 줄이 있으면 멈춘다.
종료 코드: 0 모두 통과 · 1 실패가 있음 · 2 표에 없는 구역이거나 목록이 틀림.
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from tools.qa.area_profiles import profile_of  # noqa: E402
from tools.qa.before_after import read_list  # noqa: E402

LISTS = Path(__file__).resolve().parent / "test_lists"
#: 어느 구역이든 함께 보는 시험: 스위치 · 이름과 층의 규칙 · 모두가 쓰는 바탕.
EVERY_AREA = ("tests/domains/test_new_areas.py", "tests/domains/test_area_guard.py", "tests/domains/test_area_job.py",
              "tests/domains/test_foms_namespace_imports.py", "tests/domains/test_core_base.py", "tests/domains/test_core_people.py",
              "tests/domains/test_core_settings.py", "tests/harness/test_clean_area.py",
              "tests/contracts/runtime/test_layer_dependency_ratchet.py")
SWITCH, PARTIAL = "FOMS_NEW_AREAS", "FOMS_NEW_AREAS_PARTIAL"
PYTEST = (sys.executable, "-m", "pytest", "-q", "--maxfail=20", "-p", "no:cacheprovider", "-n", "4")


def listed(lines: list[str], root: Path = ROOT) -> list[str]:
    """목록의 줄을 시험 파일로 푼다. 아무것도 안 걸리는 줄이 있으면 LookupError."""
    out: list[str] = []
    for line in lines:
        found = sorted(path.relative_to(root).as_posix() for path in root.glob(line))
        if not found:
            raise LookupError(f"맞는 시험 파일이 없는 줄: {line}")
        out += found
    return list(dict.fromkeys(out))


def environments(areas: list[str]) -> dict[str, dict[str, str]]:
    """{찍을 이름: 환경변수}. 옛 코드 쪽은 이 창에 켜져 있을지 모르는 스위치를 끈다."""
    plain = {name: value for name, value in os.environ.items() if name not in (SWITCH, PARTIAL)}
    return {"옛 코드": plain, "새 코드": {**plain, SWITCH: ",".join(areas), PARTIAL: "1"}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("areas", nargs="+", metavar="구역")
    args = ap.parse_args(argv)
    try:
        files = listed([line for area in args.areas for line in read_list(str(LISTS / profile_of(area).tests))])
    except LookupError as err:
        print(err)
        return 2
    codes = {}
    for name, env in environments(args.areas).items():
        print(f"== {name}", flush=True)
        codes[name] = subprocess.run([*PYTEST, *files, *EVERY_AREA], cwd=ROOT, env=env, check=False).returncode
    print(" · ".join(f"{name} {'통과' if code == 0 else f'실패({code})'}" for name, code in codes.items()))
    return int(any(codes.values()))


if __name__ == "__main__":
    raise SystemExit(main())
