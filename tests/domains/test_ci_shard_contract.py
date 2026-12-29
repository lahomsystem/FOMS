"""CI 본 스위트 조각 나누기(CI-SHARD-01) 계약.

ci.yml 의 조각 수와 FOMS_TEST_SHARD 의 N 이 어긋나면 일부 테스트 파일이 어느 조각에서도
돌지 않는다 — 조용히 빠지는 red 가 가장 비싸다. 1번 조각만 맡는 스텝(문서 계약·Redis·UI 구조·
디자인 lint)이 조각마다 되풀이되거나 한 번도 안 도는 것도 막는다.
"""
from __future__ import annotations

import re
from pathlib import Path

import json

from tests.conftest import ci_shard_of, ci_shard_plan, ci_shard_static_plan

REPO_ROOT = Path(__file__).resolve().parents[2]
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
SHARD_ONE_STEPS = (
    "Run design SSOT lint",
    "Run docs-facing contracts (docs-only change)",
    "Run Redis lane (RQ positive path / rq API drift)",
    "Run UI structural tests (no Playwright PNG regression)",
)


def _ci_text() -> str:
    # CI 러너에는 PyYAML 이 없다(requirements 밖) — 글자로 읽는다.
    return CI_WORKFLOW.read_text(encoding="utf-8").replace("\r\n", "\n")


def _shards() -> list[int]:
    match = re.search(r"^\s+shard: \[([\d,\s]+)\]\s*$", _ci_text(), re.MULTILINE)
    assert match, "ci.yml test 잡에 matrix.shard 목록이 없다"
    return [int(x) for x in match.group(1).split(",")]


def _step_block(name: str) -> str:
    text = _ci_text()
    start = text.index(f"    - name: {name}\n")
    end = text.find("\n    - name:", start + 1)
    return text[start:] if end < 0 else text[start:end]


def test_matrix_and_shard_env_agree() -> None:
    shards = _shards()
    assert shards == list(range(1, len(shards) + 1)) and len(shards) >= 2
    assert re.search(r"^\s+fail-fast: false\s*$", _ci_text(), re.MULTILINE)
    expected = 'FOMS_TEST_SHARD: "${{ matrix.shard }}/' + str(len(shards)) + '"'
    assert expected in _step_block("Run tests")


def test_single_owner_steps_run_on_shard_one_only() -> None:
    for name in SHARD_ONE_STEPS:
        if_line = next(
            (line for line in _step_block(name).splitlines() if line.strip().startswith("if:")), ""
        )
        assert "matrix.shard == 1" in if_line, name


def test_frontend_parts_cover_every_test_and_stay_out_of_the_server_shards() -> None:
    """화면 코드 시험은 따로 도는 job 이 몫으로 나눠 맡는다. 몫의 수와 --shard 의 뒤 숫자가 어긋나면 일부 시험이 조용히 빠지고,
    서버 시험 조각이 다시 떠맡으면 그 조각만 25분 제한에 걸린다(2026-12-29)."""
    job, _, server = _ci_text().partition("\n  frontend:\n")[2].partition("\n  test:\n")
    parts = re.search(r"^\s+part: \[([\d,\s]+)\]\s*$", job, re.MULTILINE)
    assert parts and server
    count = len(parts.group(1).split(","))
    assert [int(part) for part in parts.group(1).split(",")] == list(range(1, count + 1))
    assert f"run: npm test -- --shard=${{{{ matrix.part }}}}/{count}\n" in job
    assert "run: npm run build\n" in job
    assert "npm " not in "\n".join(line for line in server.splitlines() if not line.lstrip().startswith("#"))


def _test_files() -> list[str]:
    """본 스위트가 모으는 파일 — ci.yml `Run tests` 의 --ignore 와 같게 tests/visual·harness 를 뺀다."""
    return sorted(
        rel
        for rel in (p.relative_to(REPO_ROOT).as_posix() for p in (REPO_ROOT / "tests").rglob("test_*.py"))
        if not rel.startswith(("tests/visual/", "tests/harness/"))
    )


def test_every_test_file_lands_in_exactly_one_shard() -> None:
    total = len(_shards())
    files = _test_files()
    assert len(files) > 500
    plan = ci_shard_plan(files, total)
    assert sorted(plan) == files  # 모든 파일이 정확히 한 번
    assert set(plan.values()) == set(range(1, total + 1))  # 빈 조각 없음
    # Windows 구분자로 넘겨도 같은 배정이다(로컬 = Linux CI).
    assert ci_shard_plan([f.replace("/", "\\") for f in files], total) == plan
    # 순서를 바꿔 넘겨도 같은 배정이다(xdist 워커마다 수집 순서가 달라도 된다).
    assert ci_shard_plan(list(reversed(files)), total) == plan


def test_recorded_durations_balance_shards() -> None:
    """기록 시간 기준 가장 무거운 조각이 평균보다 15% 넘게 무겁지 않다(crc32 때는 +20%).

    1번 조각은 시험 밖 스텝만큼 먼저 찬 것으로 치므로 그 값을 더해 견준다.
    """
    import tests.conftest as shard_conftest

    total = len(_shards())
    seconds = json.loads((REPO_ROOT / "tests" / "ci_shard_durations.json").read_text(encoding="utf-8"))["seconds"]
    files = _test_files()
    covered = sum(1 for f in files if f in seconds) / len(files)
    assert covered >= 0.6, f"조각 시간 기록이 낡았다({covered:.0%}) — tools/harness/refresh_ci_shard_durations.py"
    plan = ci_shard_plan(files, total)
    loads = [0.0] * total
    for f, shard in plan.items():
        loads[shard - 1] += seconds.get(f, 0.0)
    loads[0] += shard_conftest._SHARD_ONE_HEAD_START_SECONDS
    assert max(loads) <= sum(loads) / total * 1.15, loads


def test_shard_one_carries_less_test_weight_for_its_extra_steps() -> None:
    """2026-12-01: 1번 조각은 Redis 컨테이너 · Redis 시험 · UI 구조 스텝(CI 약 36초)을 더 진다. 실제 배정에서
    1번의 시험 무게가 다른 조각보다 그만큼(시간표 초로 100 이상 — 시간표 1초는 CI 0.27 ~ 0.36초) 가벼워야 한다.
    먼저 찬 값이 15 일 때는 CI 4초어치라 1번이 15번 중 12번 가장 오래 걸렸다. 나머지 조각끼리는 고르다."""
    import tests.conftest as shard_conftest

    total = len(_shards())
    table = json.loads((REPO_ROOT / "tests" / "ci_shard_durations.json").read_text(encoding="utf-8"))
    plan = ci_shard_static_plan(total, _CI_IGNORED)
    loads = [0.0] * total
    for path, shard in plan.items():
        loads[shard - 1] += (
            table["seconds"].get(path, 0.0) + table["tests"].get(path, 0) * shard_conftest._SHARD_SECONDS_PER_TEST
        )
    others = loads[1:]
    assert min(others) - loads[0] >= 100, loads
    assert max(others) - min(others) <= max(others) * 0.05, loads


def test_test_count_adds_weight(tmp_path, monkeypatch) -> None:
    """기록 초로만 나누면 시험이 훨씬 많은 조각이 더 걸린다(2026-12-01 조각별 측정: 기록 초가 같고 시험만
    3,852개 많은 조각이 16초 더). 파일 무게에 시험 개수 × 개당 고정 시간을 더한다.

    아래 숫자 예가 흔들리지 않게 두 상수를 이 시험 안에서 못 박는다(실제 값은 측정으로 바뀐다)."""
    import tests.conftest as shard_conftest

    table = tmp_path / "durations.json"
    table.write_text(json.dumps({"seconds": {f"tests/{n}.py": 100.0 for n in "abcd"}}), encoding="utf-8")
    monkeypatch.setattr(shard_conftest, "_SHARD_DURATIONS_PATH", str(table))
    monkeypatch.setattr(shard_conftest, "_SHARD_ONE_HEAD_START_SECONDS", 15.0)
    monkeypatch.setattr(shard_conftest, "_SHARD_SECONDS_PER_TEST", 0.06)
    files = [f"tests/{n}.py" for n in "abcd"]
    # 개수 무게가 없으면 기록 초만으로 번갈아 나눈다(1번 조각은 15초 먼저 찬 것으로 친다).
    assert ci_shard_plan(files, 2) == {"tests/a.py": 2, "tests/b.py": 1, "tests/c.py": 2, "tests/d.py": 1}
    # a 에 시험이 2,000개면(2,000 × 0.06 = 120초) a 혼자 한 조각을 채운다.
    counts = {"tests\\a.py": 2000, "tests/b.py": 1, "tests/c.py": 1, "tests/d.py": 1}
    plan = ci_shard_plan(files, 2, test_counts=counts)
    assert plan == {"tests/a.py": 2, "tests/b.py": 1, "tests/c.py": 1, "tests/d.py": 1}
    assert ci_shard_plan(list(reversed(files)), 2, test_counts=dict(reversed(list(counts.items())))) == plan


#: ci.yml `Run tests` 의 --ignore 와 같은 접두사(저장소 기준, `/` 로 끝남).
_CI_IGNORED = ("tests/harness/", "tests/visual/")


def test_static_plan_covers_every_file_before_collection() -> None:
    """2026-12-01: 조각을 수집 전에 정한다. 디스크 목록만으로 만든 배정이 본 스위트 파일 전부를 덮고,
    --ignore 한 폴더는 무게를 차지하지 않는다."""
    total = len(_shards())
    files = _test_files()
    plan = ci_shard_static_plan(total, _CI_IGNORED)
    assert sorted(plan) == files
    assert set(plan.values()) == set(range(1, total + 1))
    assert not any(path.startswith(_CI_IGNORED) for path in plan)
    for path in files:
        assert ci_shard_of(path, total, _CI_IGNORED) == plan[path]
        assert ci_shard_of(path.replace("/", "\\"), total, _CI_IGNORED) == plan[path]


def test_path_missing_from_the_plan_still_lands_in_exactly_one_shard() -> None:
    """표에 없는 경로(디스크 목록과 pytest 수집이 어긋난 경우)도 정확히 한 조각이 맡는다 — 조용히 빠지지 않는다."""
    total = len(_shards())
    for path in ("tests/domains/test_not_on_disk_yet.py", "tests/harness/test_ignored_but_asked.py", "other/test_x.py"):
        shard = ci_shard_of(path, total, _CI_IGNORED)
        assert 1 <= shard <= total
        assert ci_shard_of(path, total, _CI_IGNORED) == shard  # 같은 답


def test_recorded_test_counts_cover_the_suite() -> None:
    """수집 전에 정하므로 시험 개수는 시간표에서 읽는다. 표가 낡으면 균형이 나빠진다(빠지는 파일은 없다)."""
    recorded = json.loads((REPO_ROOT / "tests" / "ci_shard_durations.json").read_text(encoding="utf-8")).get("tests", {})
    files = _test_files()
    covered = sum(1 for f in files if f in recorded) / len(files)
    assert covered >= 0.6, f"시험 개수 기록이 낡았다({covered:.0%}) — tools/harness/refresh_ci_shard_durations.py"


def test_ignore_hook_keeps_each_file_in_exactly_one_shard(monkeypatch) -> None:
    """`pytest_ignore_collect` 를 조각마다 직접 불러, 파일마다 정확히 한 조각만 남기는지 본다."""
    import tests.conftest as shard_conftest

    class _Config:
        class invocation_params:
            dir = REPO_ROOT

        @staticmethod
        def getoption(name, default=None):
            return ["tests/visual", "tests/harness"] if name == "ignore" else default

    total = len(_shards())
    files = _test_files()
    keepers: dict[str, list[int]] = {path: [] for path in files}
    for index in range(1, total + 1):
        monkeypatch.setenv("FOMS_TEST_SHARD", f"{index}/{total}")
        for path in files:
            if shard_conftest.pytest_ignore_collect(REPO_ROOT / path, _Config) is None:
                keepers[path].append(index)
        # 폴더 · 시험 파일이 아닌 것은 건드리지 않는다(conftest · 지원 모듈이 조각마다 다 읽힌다).
        assert shard_conftest.pytest_ignore_collect(REPO_ROOT / "tests" / "domains", _Config) is None
        assert shard_conftest.pytest_ignore_collect(REPO_ROOT / "tests" / "conftest.py", _Config) is None
    assert all(len(kept) == 1 for kept in keepers.values()), [p for p, k in keepers.items() if len(k) != 1][:5]
    monkeypatch.delenv("FOMS_TEST_SHARD")
    assert shard_conftest.pytest_ignore_collect(REPO_ROOT / files[0], _Config) is None  # 변수가 없으면 아무것도 안 한다


def test_conftest_hook_reads_shard_env() -> None:
    conftest = (REPO_ROOT / "tests" / "conftest.py").read_text(encoding="utf-8")
    assert re.search(r'os\.environ\.get\("FOMS_TEST_SHARD"', conftest)
    assert "def pytest_ignore_collect(collection_path, config):" in conftest  # 수집 전에 건너뛴다
    assert "config.hook.pytest_deselected(items=drop)" in conftest  # 경로를 직접 준 실행도 거른다
    assert conftest.count("ci_shard_of(") >= 3  # 두 훅이 같은 배정 함수를 쓴다
