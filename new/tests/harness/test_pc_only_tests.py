"""GitHub 가 못 하는 시험을 가려내는 규칙 — tools/harness/pc_only_tests.py.

여기서 빠뜨린 시험은 PC 에서도 GitHub 에서도 돌지 않는다. 그래서 잡아야 할 예와 잡으면 안 될 예를 나란히 둔다.
이 파일이 그 규칙에 스스로 걸리지 않게, 찾는 글자는 쪼개 적는다.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools" / "harness"))

import pc_only_tests as pc  # noqa: E402
from smoke_index import TestPool  # noqa: E402

PLAY = "play" + "wright"
SKIP_IF = "@pytest.mark.skip" + "if("
SKIP = "pytest.skip" + "("
WIN = "win" + "32"
CI = f"""
    - name: Run tests
      run: python -m pytest --ignore=tests/visual tests/visual/test_wrong_step.py
    - name: {pc.VISUAL_STEP}
      run: |
        python -m pytest -q \\
          tests/visual/test_listed.py \\
          -p no:x
    - name: Later step
      run: python -m pytest tests/visual/test_later_step.py
"""


def found(text: str, path: str = "tests/domains/test_x.py", helpers: dict[str, str] | None = None) -> bool:
    return path in pc.find({path: text}, helpers or {}, CI)


@pytest.mark.parametrize("text", [
    f"from {PLAY}.sync_api import expect\n",
    f"sync_api = pytest.importorskip('{PLAY}.sync_api')\n",
    f"from {PLAY}.async_api import async_{PLAY}\n",
    f"with sync_{PLAY}() as p: ...\n",
])
def test_브라우저를_띄우는_시험은_PC_몫이다(text: str) -> None:
    assert found(text)


@pytest.mark.parametrize("text", [
    f"cmd = ['pytest', '-p', 'no:{PLAY}']\n",
    f"# {PLAY} 없이 화면 글만 본다\n",
    "from bs4 import BeautifulSoup\n",
])
def test_브라우저_이름만_말하는_시험은_GitHub_몫이다(text: str) -> None:
    assert not found(text)


def test_브라우저를_대신_띄워_주는_도우미를_부르면_PC_몫이다() -> None:
    helpers = {
        "tests/domains/_screen_tool.py": f"from {PLAY}.sync_api import Page\n",
        "tests/domains/_plain_tool.py": "X = 1\n",
        "tests/visual/conftest.py": f"from {PLAY}.sync_api import Page\n",
    }
    assert found("from tests.domains._screen_tool import open_page\n", helpers=helpers)
    assert not found("from tests.domains._plain_tool import X\n", helpers=helpers)
    assert not found("from tests.domains._screen_tools import X\n", helpers=helpers)  # 이름이 다른 파일
    assert not found("TEXT = Path('tests/conftest.py').read_text()\n", helpers=helpers)


@pytest.mark.parametrize("text", [
    f'{SKIP_IF}sys.platform != "{WIN}", reason="윈도우 전용")\n',
    f'{SKIP_IF}os.name != "nt", reason="x")\n',
    f"{SKIP_IF}os.name != 'nt', reason='x')\n",
    f'{SKIP_IF}not _IS_WIN, reason="DPAPI is Windows-only")\n',
    f'{SKIP_IF}\n    not HERE,\n    reason="Windows 뮤텍스",\n)\n',
    f'{SKIP}"윈도우에서만 켜는 서버다")\n',
    f'{SKIP_IF}shutil.which("powershell") is None, reason="x")\n',
])
def test_윈도우가_아니면_건너뛰는_시험은_PC_몫이다(text: str) -> None:
    assert found(text)


@pytest.mark.parametrize("text", [
    f'{SKIP_IF}shutil.which("node") is None, reason="node 없음")\n',
    f'{SKIP}"node 없음")\n',
    f'if sys.platform == "{WIN}":\n    path = "C:/x"\n',  # 윈도우에서 다르게 할 뿐 건너뛰지 않는다
    f'{SKIP_IF}NODE is None, reason="x")\ndef test_a(): assert os.name in ("nt", "posix")\n',  # 괄호 밖의 글자
])
def test_다른_까닭으로_건너뛰는_시험은_GitHub_몫이다(text: str) -> None:
    assert not found(text)


def test_화면_폴더는_ci_에_적힌_파일만_GitHub_몫이다() -> None:
    names = ["listed", "wrong_step", "later_step", "forgotten"]
    tests = {f"tests/visual/test_{n}.py": "X = 1\n" for n in names} | {"tests/domains/test_y.py": "X = 1\n"}
    assert set(pc.find(tests, {}, CI)) == {f"tests/visual/test_{n}.py" for n in names[1:]}
    assert set(pc.find(tests, {}, "jobs: {}\n")) == {f"tests/visual/test_{n}.py" for n in names}  # 단계를 못 찾으면 PC 가 다 맡는다


def test_진짜_저장소에서_가려낸다() -> None:
    pool = TestPool(ROOT)
    res = pc.find(pool.texts, pool.helpers, (ROOT / pc.CI_WORKFLOW).read_text(encoding="utf-8"))
    must = {
        "tests/domains/test_upload_shrink_real_browser.py", "tests/domains/test_upload_screens_coverage.py",  # 뒤의 것은 도우미로만 띄운다
        "tests/domains/test_backfill_artifact_crypto.py", "tests/postgres/test_wdc_link_backfill.py",
        "tests/harness/test_push_lock.py", "tests/harness/test_smoke_steps.py", "tests/visual/test_visual_regression.py",
    }
    must_not = {
        "tests/domains/test_visual_lane_registry.py", "tests/domains/test_alembic_single_head.py", "tests/visual/test_share_ui_contract.py",
        "tests/harness/test_deploy_push.py", "tests/harness/test_smoke_select.py", "tests/harness/test_pc_only_tests.py",
    }
    assert must <= set(pool.texts) and must_not <= set(pool.texts), "본보기로 든 시험 파일이 없어졌거나 이름이 바뀌었습니다"
    assert must <= set(res), f"GitHub 도 PC 도 돌리지 않게 되는 시험: {sorted(must - set(res))}"
    assert not must_not & set(res), f"GitHub 에서 도는데 PC 가 또 돌리는 시험: {sorted(must_not & set(res))}"
    # 이름에 진짜 브라우저라고 적은 시험은 모두 잡혀야 한다
    assert {t for t in pool.texts if "real_browser" in t} <= set(res)
