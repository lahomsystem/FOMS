"""비교 도구(tools/qa/before_after.py)를 시험한다: 같은 코드는 같다고, 심은 오류는 하나도 빠짐없이 다르다고 해야 한다.

도구가 놓친 차이는 새 코드로 갈아탄 뒤 운영에서야 드러난다. 그래서 오류를 일부러 심어 보는 쪽이 이 시험의 핵심이다.
화면을 누르는 비교(same_styles)는 브라우저가 필요해 tests/visual/test_same_styles.py 가 맡는다.
"""
from __future__ import annotations

import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from tools.qa import local_pg
from tools.qa.before_after import changed_lines, clean

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://127.0.0.1:1"
VISITS = """
/qa-probe/page
PUT /qa-probe/order {"text": "가"}
POST /qa-probe/form {"text": "폼이 아니면 400"} => 400
POST /qa-probe/form form {"name": "나", "photo": "@png"} => 302
POST /qa-probe/denied {} => 403
/qa-probe/clock
POST /qa-probe/only-pg {}
POST /qa-probe/queue {}
POST /qa-probe/outbound {}
"""
WRONG_CODE = "POST /qa-probe/denied {} => 200\n"
#: 심은 오류 → 그것을 알리는 줄에 들어 있어야 하는 글.
CAUGHT = {"save": "PUT /qa-probe/order", "form": "POST /qa-probe/form form", "clock": "/qa-probe/clock",
          "pg": "POST /qa-probe/only-pg", "queue": "밖으로 나간 일", "outbound": "밖으로 나간 일"}


def _run(folder: Path, visits: str, *more: str) -> tuple[int, str]:
    folder.mkdir()
    listed = folder / "visits.txt"
    listed.write_text(visits, encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-X", "utf8", "tools/qa/before_after.py", "--old", str(ROOT), "--new", str(ROOT), "--data", "compare_probe",
         "--clock", "2026-12-01T09:00:00+09:00", "--db", "pg", "--show", "40", "--urls", str(listed), *more],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300)
    return done.returncode, done.stdout + done.stderr


@pytest.fixture(scope="module")
def runs(tmp_path_factory: pytest.TempPathFactory) -> dict[str, tuple[int, str]]:
    """서버를 띄우는 시간이 길어 두 번의 비교를 함께 돌린다."""
    try:
        local_pg.find_bin()
    except FileNotFoundError as exc:
        if os.environ.get("CI"):  # CI 에는 있어야 한다. 조용히 건너뛰면 아무도 시험하지 않는다
            raise
        pytest.skip(str(exc))
    base = tmp_path_factory.mktemp("compare")
    with ThreadPoolExecutor(2) as pool:
        same = pool.submit(_run, base / "same", VISITS, "--must-run", "foms/services/jobs/queue.py")
        planted = pool.submit(_run, base / "planted", VISITS + WRONG_CODE, "--must-run", "foms/services/ai_staff/evals.py",
                              "--new-env", "QA_PROBE_PLANT=" + ",".join(CAUGHT))
        return {"same": same.result(), "planted": planted.result()}


@pytest.mark.parametrize("number", ["al_1766400000000_{:04x}", "asd_{:012x}", "fr_{:012x}", "blank-{:012x}",
                                    "inspect_{:012x}.png", "new.{:016x}"])
def test_random_part_of_a_number_is_not_a_difference(number: str) -> None:
    """같은 코드라도 누를 때마다 달라지는 번호는 다르다고 하지 않는다."""
    assert clean(number.format(1), BASE) == clean(number.format(2), BASE)


def test_time_inside_a_number_is_a_difference() -> None:
    """AS 기록 번호에 든 시각까지 가리면, 시각을 잘못 적는 새 코드를 놓친다."""
    assert clean("al_1766400000000_0a1b", BASE) != clean("al_1766400000001_0a1b", BASE)


def test_long_row_shows_the_place_that_differs() -> None:
    """DB 한 줄은 수천 자라서, 앞만 보여 주면 어디가 다른지 알 수 없다."""
    same = "가" * 3000
    lines = changed_lines([same + "옛값", "그대로"], [same + "새값", "그대로"])
    assert [line[-2:] for line in lines[1:]] == ["옛값", "새값"]
    assert max(map(len, lines)) < 450


def test_same_code_is_reported_as_the_same(runs: dict[str, tuple[int, str]]) -> None:
    """같은 코드끼리 견주면 저장 · 폼 · 시각 · 대기열 · 바깥 요청이 모두 같다고 나온다."""
    code, out = runs["same"]
    assert code == 0, out


@pytest.mark.parametrize("plant", CAUGHT)
def test_planted_difference_is_caught(runs: dict[str, tuple[int, str]], plant: str) -> None:
    """심은 오류마다 그 자리를 짚어 다르다고 한다."""
    code, out = runs["planted"]
    assert code == 1, out
    assert [line for line in out.splitlines() if line.startswith("다름") and CAUGHT[plant] in line], out


def test_outbound_and_queue_differences_show_their_content(runs: dict[str, tuple[int, str]]) -> None:
    """대기열과 바깥 요청은 한 줄로 알리므로, 두 내용이 모두 찍혔는지 따로 본다."""
    out = runs["planted"][1]
    changed = [line for line in out.splitlines() if line.strip().startswith("+")]
    assert any("대기열" in line for line in changed), out
    assert any("hook.invalid" in line for line in changed), out


def test_wrong_status_on_both_sides_is_not_a_pass(runs: dict[str, tuple[int, str]]) -> None:
    """양쪽이 똑같이 거절하면 '같음'이 아니라, 바란 답이 아니라고 알린다."""
    assert "양쪽 다 403 (바란 번호 200)" in runs["planted"][1]


def test_unused_new_code_is_reported(runs: dict[str, tuple[int, str]]) -> None:
    """새 코드가 한 줄도 돌지 않았으면 통과가 아니다."""
    assert "한 줄도" in runs["planted"][1]
