"""U5b 음성 대조군 — 시안과 다르다고 알려진 옛 판 실제 화면을 비교 명령이 반드시 잡는지 본다.

옛 판 나무는 `git archive` 로 임시 폴더에 풀고(작업 트리는 건드리지 않는다), 설치 시공비 준비물 서버를
그 나무로 띄워 견준다. 브라우저(Playwright chromium)와 git 이 필요하다. 판 하나에 20초 안팎이 든다.
- 184e9da43^ : 추가 금액 창의 [추가 금액 넣기] 단추가 시안의 남색이 아니라 진한 파랑 → 다름: 바탕색
- 184e9da43  : 그 단추를 시안 색으로 고친 판 → 그 줄은 같음
- 9eb35376a^ : 설치 시공비 탭을 시안대로 다시 만들기 전 → [+ 추가] 단추가 없음
"""
from __future__ import annotations

import json
import subprocess
import tarfile
from pathlib import Path

import pytest

from tools.qa import mockup_compare as mc
from tools.qa import mockup_diff as md

ROOT = Path(__file__).resolve().parents[2]
PAY = ROOT / "docs" / "design" / "mockups" / "settlement-installer-pay.html"
REAL_STATE = "설치 시공비 > css=tr[data-settlement-ip-row] > + 추가"
OK_BUTTON = "button '추가 금액 넣기'"


@pytest.fixture(scope="module")
def trees(tmp_path_factory):
    """커밋 → 풀어 둔 나무 폴더(모듈 안에서 한 번만 푼다)."""
    made: dict[str, Path] = {}

    def get(commit: str) -> Path:
        if commit not in made:
            base = tmp_path_factory.mktemp("tree")
            tar = base / "src.tar"
            subprocess.run(["git", "archive", "--format=tar", "-o", str(tar), commit], cwd=ROOT, check=True)
            dst = base / "tree"
            with tarfile.open(tar) as tf:
                tf.extractall(dst, filter="data")
            tar.unlink()
            made[commit] = dst
        return made[commit]

    return get


def _compare(tree: Path, out: Path) -> tuple[int, dict]:
    code = mc.main(["--mockup", str(PAY), "--mock-state", "② 추가 금액 넣기", "--data", "installer_pay",
                    "--tree", str(tree), "--state", REAL_STATE, "--scope", "추가 금액 넣기",
                    "--viewport", "pc", "--out", str(out)])
    return code, json.loads((out / "report.json").read_text(encoding="utf-8"))


def _row(rep: dict, item: str) -> dict:
    hits = [r for r in rep["rows"] if r["item"] == item]
    assert hits, f"보고서에 {item} 줄이 없음: {[r['item'] for r in rep['rows']]}"
    return hits[0]


def test_old_button_color_is_caught(trees, tmp_path: Path) -> None:
    """④ 184e9da43^ 판: 끝 코드 1, [추가 금액 넣기] 줄이 '다름: 바탕색'."""
    code, rep = _compare(trees("184e9da43^"), tmp_path)
    assert code == mc.DIFF
    verdict = _row(rep, OK_BUTTON)["verdict"]
    assert verdict.startswith(md.DIFF_PREFIX + "바탕색"), verdict


def test_fixed_button_color_is_same(trees, tmp_path: Path) -> None:
    """④ 184e9da43 판: 같은 줄이 '같음'(고친 것을 헛다름으로 잡지 않는다)."""
    _code, rep = _compare(trees("184e9da43"), tmp_path)
    assert _row(rep, OK_BUTTON)["verdict"] == md.SAME


def test_missing_add_button_is_caught(trees, tmp_path: Path) -> None:
    """⑤ 9eb35376a^ 판: [+ 추가] 단추가 없어 끝 코드 1, '시안의 단추 · 창이 실제에 없음'."""
    code, rep = _compare(trees("9eb35376a^"), tmp_path)
    assert code == mc.DIFF
    assert any(n.startswith(mc.NOT_IN_REAL) and "+ 추가" in n for n in rep["notes"]), rep["notes"]
    assert (tmp_path / "side_by_side.png").is_file()
