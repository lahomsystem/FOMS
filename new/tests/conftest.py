"""Pytest fixtures for FOMS (NEXT-003)."""
import os
import time

import pytest
import werkzeug.security as _werkzeug_security
from werkzeug.security import generate_password_hash

# --- CI-KDF-01: 테스트 레인 전용 PBKDF2 반복수 완화 -------------------------------
# werkzeug 2.3 기본값은 pbkdf2:sha256:600000 이고, 해시 1회에 약 250ms 가 든다.
# tests/ 는 User 행을 채우려고 generate_password_hash 를 404 곳에서 부르는데,
# 그렇게 만든 해시 1,695 개 중 실제 대조(check_password_hash)에 쓰이는 것은 254 개뿐이다.
# 나머지는 아무도 검증하지 않을 비밀번호를 60만 번 돌리는 순수 낭비이고, 이것이
# FOMS CI `Run tests` 839초의 약 73%(실측 676초)를 차지한다.
#
# 반복수만 낮춘다. 호출부 404 곳은 그대로 두고, 코드 경로도 그대로다 — 같은 경로가
# 싸질 뿐이라 검출력 손실이 없다(전체 4,469건 A/B 에서 실패/성공 집합 완전 동일).
# 반복수는 해시 문자열에 박히므로 check_password_hash 는 정상 동작한다.
#
# generate_password_hash 는 이 상수를 **호출 시점에** 읽는다. 그래서 위 4행처럼
# 이름을 미리 바인딩(early-bound)한 모듈이 있어도 이 패치가 먹는다. 반대로
# generate_password_hash 함수 자체를 교체하는 방식은 그런 모듈에 적용되지 않는다.
#
# werkzeug 3.0 부터 method 를 비우면 기본이 scrypt 다. 테스트 404 곳은 method 없이
# 부르므로 그대로 두면 scrypt 로 바뀌어 위 완화가 통째로 무효가 된다. 함수를 바꾸지
# 않고 **함수 객체의 기본 인자**만 pbkdf2 로 돌린다 — 미리 바인딩한 이름도 같은 함수
# 객체를 가리키므로 먹는다.
#
# 운영 해싱은 foms/services/security/password_policy.py 의 hash_password 한 곳이
# method 를 명시한다(pbkdf2:sha256, PASSWORD_PBKDF2_ITERATIONS 회). 그 반복수도 호출
# 시점에 모듈 전역에서 읽으므로 여기서 함께 낮춘다. 이 파일은 tests/ 전용이며, 완화가
# 조용히 무효화되거나 운영으로 새는 것은 tests/domains/test_password_kdf_contract.py 가 봉인한다.
import foms.services.security.password_policy as _password_policy

FOMS_TEST_PBKDF2_ITERATIONS = 10
PRODUCTION_PBKDF2_ITERATIONS = _password_policy.PASSWORD_PBKDF2_ITERATIONS
_password_policy.PASSWORD_PBKDF2_ITERATIONS = FOMS_TEST_PBKDF2_ITERATIONS
_werkzeug_security.DEFAULT_PBKDF2_ITERATIONS = FOMS_TEST_PBKDF2_ITERATIONS
_gph_defaults = _werkzeug_security.generate_password_hash.__defaults__ or ("pbkdf2", 16)
_werkzeug_security.generate_password_hash.__defaults__ = ("pbkdf2",) + tuple(_gph_defaults[1:])

from tests.postgres_guard import assert_not_postgresql, assert_safe_for_schema_reset

# 1. Set environment variable for test database BEFORE importing app/db
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
_db_url = os.environ.get("DATABASE_URL", "").strip()
assert_not_postgresql(_db_url, context="pytest session (tests/conftest.py)")
os.environ["SECRET_KEY"] = "test-secret-key"
# 서버 주소는 코드에 기본값이 없다 — 시험은 가짜 주소를 깐다(없는 경우 시험은 monkeypatch.delenv).
os.environ.setdefault("FOMS_BASE_URL", "https://foms.test")

from sqlalchemy import text

from tests.support import outbound_watch

_outbound = outbound_watch.start()  # 앱을 읽는 동안 나가려는 것도 막는다

from app import app as flask_app
from db import db_session, Base, engine
from models import (
    AUTH_RATE_KEY_STATE_SEED_SQL,
    CHANNEL_CREATE_FLAG_SEED_SQL,
    CHANNEL_INBOUND_KEY_STATE_SEED_SQL,
    FEATURE_CUTOVER_FENCE_SEED_SQL,
    SECURITY_SIGNING_STATE_SEED_SQL,
    User,
)


# --- CI-SHARD-01: CI 본 스위트를 파일 단위로 N 조각 나눠 동시에 돈다 -----------------
# FOMS CI `Run tests`(약 5분)가 deploy 푸시·운영 PR 마다 한 번씩, 한 건에 두 번 도는 가장
# 긴 구간이었다(2026-11-02 계측, 설계서 docs/specs/2026-11-02-push-guard-effective-repo_SPEC.md).
# `FOMS_TEST_SHARD=i/N` 이면 i 번 조각에 배정된 테스트 파일만 남긴다. 배정은 파일 단위라 모듈
# 스코프 fixture 가 조각 사이에서 갈리지 않는다(--dist loadfile 과 같은 이유).
# 변수가 없으면(로컬 smoke·개별 실행) 아무것도 하지 않는다.
#
# 2026-12-01: 배정을 **수집 전에** 한다. 그전에는 조각마다 파일 전부를 수집한 뒤 2/3 를 버렸다 —
# 차가운 러너에서 그 수집이 조각당 62~101초였다(pytest 시작 → 첫 진행 줄, 작업 로그 7건).
# 이제 `pytest_ignore_collect` 가 남의 파일을 열기도 전에 건너뛴다. 빠지는 파일이 없다는 보장은
# "수집한 것 전체로 나눈다"에서 "배정이 경로만의 함수다"로 바뀌었다: `ci_shard_of` 는 같은
# 커밋 · 같은 --ignore 면 어느 조각 · 어느 일꾼에서도 같은 답을 내고, 표에 없는 경로도 crc32 로
# 한 조각에 떨어진다. 그래서 pytest 가 수집하려는 파일은 저마다 정확히 한 조각이 맡는다
# (계약 tests/domains/test_ci_shard_contract.py). 설계서 docs/specs/2026-12-01-ci-speed_SPEC.md.
#
# 처음엔 경로 crc32 로 나눴더니 무거운 파일이 한 조각에 몰려(기록 시간 174 · 232 · 174초) 그 조각이
# 전체를 늦췄다. 이제 tests/ci_shard_durations.json 의 파일별 시간으로 큰 파일부터 가장 덜 찬
# 조각에 넣는다. 기록에 없는 새 파일은 중간값으로 친다. 기록 갱신은
# tools/harness/refresh_ci_shard_durations.py.
_SHARD_DURATIONS_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "ci_shard_durations.json")
#: 1번 조각은 Redis 컨테이너 · Redis 시험 · UI 구조 스텝을 더 맡는다 — 그만큼 먼저 찬 것으로 친다.
#: 단위는 CI 초가 아니라 **시간표 초**다. 2026-12-01 CI 15번의 중앙값으로 1번의 시험 밖 시간이 64초(2 · 3번은
#: 27 · 29초), 곧 약 36초 더 길었다. 일꾼 넷이 나눠 돌아 시간표 1초가 CI 에서 0.27 ~ 0.3초이므로 36 ÷ 0.28 ≈ 130.
#: 전에는 15(CI 4초어치)라 1번이 15번 중 12번 가장 오래 걸렸다. 설계서 docs/specs/2026-12-01-ci-shard-one-weight_SPEC.md.
_SHARD_ONE_HEAD_START_SECONDS = 130.0
#: 시험 하나마다 드는 고정 시간(시간표 초 단위). `--durations` 는 시험 몸통 · 준비 · 정리만 재고, 일꾼마다 시험을
#: 모으는 값은 빠진다. 2026-12-01 에 조각별로 다시 쟀다(리눅스 · 일꾼 넷): 기록 초가 같고 시험만 3,852개 많은 조각이
#: 16초 더 걸렸다 → 개당 0.004초 ÷ 시간표 1초당 0.22초 ≈ 0.019, 아홉 번 잰 값에 맞추면 0.013 — 그 사이로 잡았다.
#: 전의 0.06 은 11-29 CI 한 번(208 대 264초)에서 뽑았는데, 같은 코드도 러너에 따라 1.65배까지 벌어져 한 번으로는
#: 뽑을 수 없는 값이었다. 0.06 으로 새로 나누면 무게가 같다는 두 조각이 152 대 132초였다.
_SHARD_SECONDS_PER_TEST = 0.015


def ci_shard_plan(test_paths, total: int, test_counts=None) -> dict[str, int]:
    """테스트 파일 경로 → 조각 번호(1..total). 같은 입력이면 어느 프로세스에서도 같은 답이다.

    파일 무게 = 기록 초 + 그 파일 시험 개수 × `_SHARD_SECONDS_PER_TEST`. `test_counts` 는
    {파일 경로: 시험 개수}(없으면 개수 무게 0 — 기록 초만으로 나눈다).
    """
    import json
    import statistics

    try:
        with open(_SHARD_DURATIONS_PATH, encoding="utf-8") as handle:
            seconds = json.load(handle)["seconds"]
    except (OSError, ValueError, KeyError):
        seconds = {}
    counts: dict[str, int] = {}
    for raw, n in (test_counts or {}).items():
        key = raw.replace("\\", "/")
        counts[key] = counts.get(key, 0) + int(n)
    paths = sorted({p.replace("\\", "/") for p in test_paths})
    known = [seconds[p] for p in paths if p in seconds]
    fallback = statistics.median(known) if known else 1.0
    weight = {p: seconds.get(p, fallback) + counts.get(p, 0) * _SHARD_SECONDS_PER_TEST for p in paths}
    loads = [0.0] * total
    loads[0] = _SHARD_ONE_HEAD_START_SECONDS if total > 1 else 0.0
    plan: dict[str, int] = {}
    for path in sorted(paths, key=lambda p: (-weight[p], p)):
        target = min(range(total), key=lambda k: (loads[k], k))
        plan[path] = target + 1
        loads[target] += weight[path]
    return plan


# --- 큰 시험 줄 서기(2026-11-07, docs/specs/2026-11-07-test-run-speed_SPEC.md §2.1) ------
# 같은 PC 의 여러 창이 전체 스위트를 겹쳐 돌리면 각자 5배 느려지고 MemoryError 로 죽었다.
# xdist 일꾼 2개 이상인 실행만 컴퓨터 전체에서 한 번에 하나씩 돈다(윈도 전용, CI 무변화).
from tests import _big_run_lock, _pg_lane_notice  # noqa: E402


@pytest.hookimpl(trylast=True)
def pytest_configure(config):
    config.pluginmanager.register(_outbound)
    _big_run_lock.configure(config)


def pytest_unconfigure(config):
    _big_run_lock.unconfigure(config)


def pytest_terminal_summary(terminalreporter):
    _pg_lane_notice.terminal_summary(terminalreporter)


_TESTS_ROOT = os.path.dirname(os.path.abspath(__file__))
_REPO_ROOT = os.path.dirname(_TESTS_ROOT)
_static_shard_plans: dict[tuple, dict[str, int]] = {}


def _shard_env() -> tuple[int, int] | None:
    """`FOMS_TEST_SHARD=i/N` → (i, N). 변수가 없으면 None."""
    spec = os.environ.get("FOMS_TEST_SHARD", "").strip()
    if not spec:
        return None
    index, total = (int(part) for part in spec.split("/", 1))
    if not 1 <= index <= total:
        raise pytest.UsageError(f"FOMS_TEST_SHARD={spec!r}: 1..N 범위가 아니다")
    return index, total


def _repo_relative(path) -> str:
    return os.path.relpath(os.fspath(path), _REPO_ROOT).replace(os.sep, "/")


def _ignored_prefixes(config) -> tuple[str, ...]:
    """`--ignore` 로 뺀 경로(저장소 기준, `/` 로 끝남). 뺀 파일이 조각 무게를 차지하지 않게 한다."""
    base = os.fspath(config.invocation_params.dir)
    prefixes = set()
    for raw in config.getoption("ignore", None) or ():
        prefixes.add(_repo_relative(os.path.join(base, os.fspath(raw))).rstrip("/") + "/")
    return tuple(sorted(prefixes))


def ci_shard_static_plan(total: int, ignored: tuple[str, ...] = ()) -> dict[str, int]:
    """디스크의 `tests/**/test_*.py` → 조각 번호. 파일을 열지 않고(수집 전) 정한다.

    시험 개수는 시간표의 `tests` 를 쓴다. 표에 없는 새 파일만 소스에서 `def test_` 를 센다.
    """
    import json
    import re

    key = (total, ignored)
    if key in _static_shard_plans:
        return _static_shard_plans[key]
    files = []
    for folder, dirnames, filenames in os.walk(_TESTS_ROOT):
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name.startswith("test_") and name.endswith(".py"):
                rel = _repo_relative(os.path.join(folder, name))
                if not rel.startswith(ignored):
                    files.append(rel)
    try:
        with open(_SHARD_DURATIONS_PATH, encoding="utf-8") as handle:
            recorded = json.load(handle).get("tests", {})
    except (OSError, ValueError):
        recorded = {}
    counts = {}
    for rel in files:
        if rel in recorded:
            counts[rel] = int(recorded[rel])
            continue
        try:
            with open(os.path.join(_REPO_ROOT, rel), encoding="utf-8", errors="replace") as handle:
                counts[rel] = len(re.findall(r"^\s*(?:async\s+)?def test_", handle.read(), re.MULTILINE))
        except OSError:
            counts[rel] = 0
    plan = ci_shard_plan(files, total, test_counts=counts)
    _static_shard_plans[key] = plan
    return plan


def ci_shard_of(rel_path: str, total: int, ignored: tuple[str, ...] = ()) -> int:
    """테스트 파일 하나가 갈 조각(1..total). 표에 없는 경로도 crc32 로 정확히 한 조각에 간다."""
    import zlib

    rel = rel_path.replace("\\", "/")
    shard = ci_shard_static_plan(total, ignored).get(rel)
    return shard if shard is not None else zlib.crc32(rel.encode("utf-8")) % total + 1


def pytest_ignore_collect(collection_path, config):
    """남의 조각 파일은 열기 전에 건너뛴다(수집 · import 비용을 조각 수만큼 나눈다)."""
    shard = _shard_env()
    if shard is None or collection_path.is_dir():
        return None
    name = collection_path.name
    if not (name.startswith("test_") and name.endswith(".py")):
        return None
    index, total = shard
    if ci_shard_of(_repo_relative(collection_path), total, _ignored_prefixes(config)) != index:
        return True
    return None


def pytest_collection_modifyitems(config, items):
    # 경로를 직접 준 실행(`pytest tests/x/test_a.py`)은 pytest_ignore_collect 를 거치지 않는다.
    # 같은 배정 함수로 한 번 더 거른다 — 정상 경로에서는 버릴 것이 없다.
    shard = _shard_env()
    if shard is None:
        return
    index, total = shard
    ignored = _ignored_prefixes(config)
    keep, drop = [], []
    for item in items:
        (keep if ci_shard_of(item.nodeid.split("::", 1)[0], total, ignored) == index else drop).append(item)
    if drop:
        config.hook.pytest_deselected(items=drop)
        items[:] = keep


# --- CI-SCHEMA-01: 스키마는 세션에 한 번, 데이터만 테스트마다 비운다 ------------
# 예전에는 `app` fixture 가 테스트마다 83 개 테이블을 create_all 하고 drop_all 했다
# (1 사이클 65.9ms x 2,234 회 = 약 146 초, CI `Run tests` 의 17%).
#
# 스키마는 매 테스트 동일하다. 달라야 하는 것은 데이터뿐이므로 DDL 은 세션에 한 번만
# 하고, 테스트마다 전 테이블을 비운 뒤 create_all 이 심어주던 싱글턴 시드를 다시
# 넣는다. 그래야 "격리 단독 실행" 과 같은 출발선이 된다.
#
# 이 시드 재실행이 이 변경의 핵심이다. create_all 은 순수 DDL 이 아니라 models.py 의
# after_create 이벤트를 함께 태운다(훅 8 곳 중 3 곳은 execute_if(postgresql) 이라
# SQLite 에서는 5 곳이 산다). 시드를 다시 넣지 않으면 싱글턴 행(id=1)을 전제로 하는
# 테스트가 조용히 깨진다 — tests/postgres/conftest.py 도 같은 이유로 표를 비운 뒤
# 같은 5 종을 다시 넣는다.
_SINGLETON_SEED_SQL = (
    FEATURE_CUTOVER_FENCE_SEED_SQL,
    SECURITY_SIGNING_STATE_SEED_SQL,
    AUTH_RATE_KEY_STATE_SEED_SQL,
    CHANNEL_INBOUND_KEY_STATE_SEED_SQL,
    CHANNEL_CREATE_FLAG_SEED_SQL,
)


def _reset_database_to_fresh() -> None:
    """전 테이블을 비우고 싱글턴 시드를 재주입해 create_all 직후 상태를 복원한다.

    Raises:
        Exception: DELETE/시드 실패는 그대로 올린다. 반쯤 초기화된 DB 를 다음
            테스트에 넘기는 것보다 시끄럽게 죽는 편이 낫다.
    """
    db_session.remove()
    with engine.begin() as conn:
        # SQLite 는 FK 를 강제하지 않지만, 순서를 지켜 지우면 FK 를 켠 환경에서도
        # 그대로 동작한다.
        for table in reversed(Base.metadata.sorted_tables):
            conn.execute(table.delete())
        # AUTOINCREMENT 를 쓰는 테이블이 있으면 카운터도 되돌린다. 그래야 id 를
        # 가정하는 테스트가 실행 순서에 따라 갈리지 않는다(PG 레인이 시퀀스를
        # 되돌리는 것과 같은 목적).
        has_seq = conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='sqlite_sequence'")
        ).first()
        if has_seq:
            conn.execute(text("DELETE FROM sqlite_sequence"))
        for seed_sql in _SINGLETON_SEED_SQL:
            conn.execute(text(seed_sql))


def _reset_db_derived_process_caches() -> None:
    """DB 를 비웠으면 DB 에서 센 값을 들고 있는 프로세스 캐시도 비운다.

    앞의 셋은 30초 캐시이고 열쇠가 DB 값(사용자 id 등)이다. 테스트마다 DB 를 비우고 id 를 1 부터 다시 매기므로,
    안 비우면 앞 테스트의 수가 다음 테스트 화면에 실려 실행 순서에 따라 결과가 갈린다. 수명이 테스트 도중에
    끝나면 한 테스트 안의 같은 화면 두 번도 다르다(2026-11 접목판 '스위치 끔 = 지금과 같다' 시험이 CI 에서
    아래 탭 배지 '미처리 1건' 하나 차이로 깨짐).

    * 네이버 처리 대기 수 — 처리 탭 렌더가 채우고 이력 탭 · nav 배지가 읽는다.
    * 알림 종 배지(``foms.api.notifications``) — 열쇠 사용자 id.
    * 생산 도면 판 30초 받아 오기의 주문 막힘(``sync_blocks``) — 5분 캐시, 열쇠 (주문 id, 버전, 상태, 단계). 주문 id 가 다시 1 부터라
      안 비우면 앞 테스트 주문의 막힘(보류 등)이 같은 번호 · 같은 버전의 다음 테스트 주문에 실린다.
    * 관리자 '다른 사용자로 전환' 목록(``context_processors``) — 60초 캐시, 열쇠 없음(모든 관리자 공유). 앞 테스트가 채운 때부터
      잰 60초가 뒤 테스트의 예열 요청과 세는 요청 사이에 끝나면 SQL 이 하나 는다(2026-12-01 CI, 생산 화면 쿼리 수 시험).
    """
    from foms.api.notifications import reset_badge_cache_for_tests
    from foms.services import context_processors
    from foms.services.integrations.naver_commerce.triage_count import (
        reset_triage_count_cache_for_tests,
    )
    from foms.services.production.sync_blocks import clear_sync_cache

    reset_triage_count_cache_for_tests()
    reset_badge_cache_for_tests()
    clear_sync_cache()
    # 초기화 함수를 앱 파일에 두지 않는다 — context_processors.py 가 500줄 상한(파일 크기 래칫)에 붙어 있다.
    context_processors._ADMIN_SWITCH_USERS_CACHE.update(ts=0.0, users=[])
    # 서랍 '내 시공비' 링크의 계정 짝 표(60초, 열쇠 사용자 id) — 위 관리자 목록과 같은 까닭으로 비운다.
    from foms.web.installer_pay import reset_linked_cache_for_tests

    reset_linked_cache_for_tests()
    # 팀 기본 메뉴(30초 캐시, 열쇠 없음) — 앞 테스트가 저장한 값이 뒤 테스트에 실리지 않게 비운다.
    from foms.services.common.menu_choice import clear_cache as clear_menu_choice_cache

    clear_menu_choice_cache()


@pytest.fixture(scope="session")
def _schema():
    """세션에 한 번만 스키마를 만든다(after_create 시드 포함)."""
    # 엔진 기준 가드가 **먼저** 온다. env 문자열만 보면, conftest 보다 먼저 db 를 import 한
    # 파일 하나가 엔진을 로컬 Postgres 에 묶어 놓아도 "sqlite 니까 안전"으로 통과한다
    # (2026-08-23 그렇게 로컬 dev DB 테이블 86개가 드롭됐다).
    assert_safe_for_schema_reset(
        os.environ.get("DATABASE_URL", ""),
        context="tests/conftest.py session schema setup",
        engine=engine,
    )
    Base.metadata.create_all(bind=engine)

    yield

    db_session.remove()
    assert_safe_for_schema_reset(
        os.environ.get("DATABASE_URL", ""),
        context="tests/conftest.py session schema teardown",
        engine=engine,
    )
    Base.metadata.drop_all(bind=engine)


@pytest.fixture(autouse=True)
def _still_area_switches():
    """시험마다 '모두 옛 코드'에서 시작하고, 도중에 구역 스위치를 DB 에서 다시 읽지 않는다.

    서버는 3초마다 한 번 읽는다. 바쁜 컴퓨터에서 시험이 3초를 넘기면 그 한 번이 조회 횟수에 섞여 어쩌다 깨진다.
    켠 구역의 표식은 릴리스 값에 붙지 않게 재운다. 붙으면 옛 코드와 새 코드의 답을 견주는 시험이 그 표식 하나로 갈린다.
    표식은 ``tests/domains/test_switch_opens_whole_page.py`` 가 따로 본다.
    """
    from foms.platform import area_switch
    from foms.services.common import release_watch

    kept = area_switch.REMEMBER_SECONDS, area_switch._remembered
    kept_mark, release_watch.new_areas_mark = release_watch.new_areas_mark, lambda: ""
    area_switch.REMEMBER_SECONDS = 3600.0
    area_switch._remembered = area_switch.Remembered(time.monotonic(), {})
    yield
    area_switch.REMEMBER_SECONDS, area_switch._remembered = kept
    release_watch.new_areas_mark = kept_mark


@pytest.fixture(autouse=True)
def _isolate_team_menu_defaults(request):
    """팀 기본 메뉴(``team_menu_defaults`` 줄 + 30초 기억)가 시험 사이로 새지 않게 한다.

    ``app`` 을 안 쓰는 순수 함수 시험은 DB 를 비우지 않으므로, 앞 시험이 저장한 줄(또는 30초 기억)을 그대로 읽는다.
    시작 · 끝마다 기억을 비우고, 스키마를 쓴 시험이면 끝에 그 줄도 지운다.
    """
    from foms.services.common.menu_choice import SETTINGS_KEY, clear_cache
    from models import SystemSetting

    clear_cache()
    yield
    clear_cache()
    if "_schema" in request.fixturenames:
        db_session.remove()
        with engine.begin() as conn:
            conn.execute(SystemSetting.__table__.delete().where(SystemSetting.setting_key == SETTINGS_KEY))
        db_session.remove()


@pytest.fixture
def app(_schema):
    """Flask app with TESTING config and in-memory DB."""
    flask_app.config["TESTING"] = True

    # 이전 테스트가 남긴 행을 지우고 시드를 되돌린다. 테스트 **시작** 시점에
    # 비우므로, app fixture 를 쓰지 않는 테스트가 중간에 무엇을 남겨도 출발선이
    # 같다.
    _reset_database_to_fresh()
    _reset_db_derived_process_caches()

    yield flask_app

    db_session.remove()

@pytest.fixture
def client(app):
    """Test client."""
    return app.test_client()

@pytest.fixture
def login(client):
    """Login helper. Creates admin user and logs in."""
    # Create admin user
    user = User(
        username="admin", 
        password=generate_password_hash("admin"), 
        role="admin",
        name="Admin User"
    )
    db_session.add(user)
    db_session.commit()

    # Login
    client.post("/login", data={
        "username": "admin",
        "password": "admin"
    }, follow_redirects=True)
    
    return client


@pytest.fixture
def auth_client(app):
    """Test client with an authenticated admin session."""
    # Ensure table exists
    Base.metadata.create_all(bind=engine)

    # Create admin user if not exists
    existing = db_session.query(User).filter_by(username="testadmin").first()
    if not existing:
        user = User(
            username="testadmin",
            password=generate_password_hash("testpass"),
            role="ADMIN",
            name="Test Admin",
        )
        db_session.add(user)
        db_session.commit()

    client = app.test_client()
    client.post("/login", data={"username": "testadmin", "password": "testpass"}, follow_redirects=True)
    return client
