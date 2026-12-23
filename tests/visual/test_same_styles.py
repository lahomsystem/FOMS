"""화면 비교 도구(tools/qa/same_styles.py)를 시험한다: 눌러야 나오는 글이 달라진 것까지 잡아야 한다."""
from __future__ import annotations

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from tools.qa import same_styles

ROOT = Path(__file__).resolve().parents[2]


def _run(folder: Path, *more: str) -> tuple[int, str]:
    folder.mkdir()
    listed = folder / "visits.txt"
    listed.write_text("/qa-probe/page\n/qa-probe/page >> #open\n", encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-X", "utf8", same_styles.__file__, "--old", str(ROOT), "--new", str(ROOT), "--data", "compare_probe",
         "--sizes", "pc", "--clock", "2026-12-01T09:00:00+09:00", "--urls", str(listed), *more],
        cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=300)
    return done.returncode, done.stdout + done.stderr


def test_only_the_screen_after_the_click_is_different(tmp_path: Path) -> None:
    """같은 코드는 같고, 누른 뒤의 글만 바꾸면 누른 화면에서만 다르다고 한다."""
    with ThreadPoolExecutor(2) as pool:
        same = pool.submit(_run, tmp_path / "same")
        planted = pool.submit(_run, tmp_path / "planted", "--new-env", "QA_PROBE_PLANT=click")
    code, out = same.result()
    assert code == 0, out
    code, out = planted.result()
    assert code == 1, out
    different = [line for line in out.splitlines() if line.startswith("다름")]
    assert len(different) == 1 and "#open" in different[0], out
