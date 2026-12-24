#!/usr/bin/env python3
"""P1 — 스테이징 성능 게이트 봇 (배포 후 검증 / production 승격 전 필수).

취지: "커밋→푸쉬→사용자가 느려짐 발견→분석→패치" 악순환에서 발견 주체를
사용자 → 봇으로 옮긴다. 배포된 스테이징(lahom-dev)에 로그인 → 9개 primary
fragment 경로와 실측 날짜칩 hot path 를 반복 측정 → 커밋된 예산
(``perf_budgets.json``)과 비교해 초과 시 exit 1 로 승격을 차단한다.

판정 철학 v2 (절대 준수 — 창 분산·tail 오염 면역):
  - 경로 TTFB 대표값은 warm 표본 **최솟값(min)**. tail(2~9s)은 값을 올리기만 하므로
    min 은 tail 오염에 완전 면역이고, 균일 서버 회귀(N+1 추가 등)는 전 표본을 올려
    min 도 상승 → 감지가 유지된다. (median/p95 는 리포트 정보로만 보존; 판정 미사용.)
  - 매 런 시작 시 무인증 ``GET {base}/healthz`` 를 반복 측정한 **min = 그 창의 네트워크
    베이스 RTT**. 판정값 = ``ttfb_min(path) − ttfb_min(healthz)`` = **서버+페이로드 델타**로,
    시간대별 베이스 RTT 분산(창 분산)을 상쇄해 빠른 창에 시드한 예산이 정상 창을
    오탐하던 실전 결함을 근본 제거한다.
  - **서버 처리시간 판정(v3, 2026-10-02)**: 인증 응답의 ``Server-Timing: app;dur=`` min 을
    경로별 ``server_ms_min_max`` 예산과 비교한다. 네트워크 RTT 가 아예 안 섞인다 — healthz
    min 이 7표본 안에서 134~258ms 로 흔들려, 절대 TTFB 가 같아도 델타가 부풀어 4연속 오탐한
    실사례(2026-10-01 PR #487)의 근본 수정. 예산·헤더가 있으면 TTFB 델타는 정보용, 없으면
    예전 TTFB 델타 판정으로 폴백한다(배포·게이트 순서가 엇갈려도 안전).
  - **기계 빠르기 보정**: Railway 공유 호스트는 이웃이 바쁘면 서버 시간도 2배가 된다(같은 날
    100→190ms, 서비스 CPU 5%). 런마다 로그인 ``GET /healthz/cpu``(늘 같은 순수 계산) min 을
    재서 ``_global.cpu_calib_ref_ms`` 대비 느린 만큼만 서버 시간 예산을 늘린다(줄이지는 않음).
  - p95/최댓값은 **판정에 절대 넣지 않는다**(정보용). 정밀 서버 회귀는 render_ms·바이트·
    쿼리 계약이 잡는다.
  - render_ms 도 **min 으로 판정**(TTFB 와 동일 tail 면역). 진짜 render 회귀(N+1·무거운
    루프)는 전 표본을 올려 min 도 오르지만, CI CPU 경합·GC 로 인한 단일 슬로우 샘플은
    max 만 올리고 min 은 불변 → 노이즈 면역. max_render_ms 는 정보용으로만 보존.
  - 바이트 판정은 **전송(wire, 압축) 바이트** = 실사용 다운로드 비용. 응답은 br/gzip 으로
    압축 전송되므로 반복 큰 마크업(10~15:1 압축)은 wire 가 거의 안 늘어 오탐하지 않고, 진짜
    무거운 추가만 잡는다. 해압(decompressed) 바이트는 정보용으로만 보존한다.

exit code:
  0 = PASS, 1 = FAIL(예산 초과), 2 = 크리덴셜 부재/로그인 실패(게이트 SKIP ≠ 실패).
  --advisory: 예산 초과여도 exit 0(job fail 대신 경고 어노테이션만) — deploy 푸시용 비블로킹 조기 신호.

크리덴셜은 환경변수로만 읽는다(argv 금지 — 셸 히스토리 유출 방지):
  FOMS_STAGING_USERNAME / FOMS_STAGING_PASSWORD, base 는 --base(기본 lahom-dev).
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
import statistics
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import requests

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# SSOT: 9 primary 경로는 foms/services/common/erp_navigation_contract.py 에서 읽는다.
# (static/js/runtime/erp-shell.js PRIMARY_NAV_PATHS 와 동일 잠금판; 서버 계약과 byte-match)
# 주의: `from foms...` 패키지 import 는 foms/__init__ 연쇄가 folium 등 앱 전체 의존성을
# 끌어와 CI(최소 설치: requests 만)에서 ModuleNotFoundError 로 죽는다(첫 자동 런 실증).
# 모듈 파일을 직접 로드해 패키지 init 을 우회한다 — SSOT 파일은 동일.
import importlib.util as _ilu

def _load_module_file(name: str, rel_path: str):
    """패키지 __init__ 연쇄 없이 단일 모듈 파일 로드(CI 최소 의존 유지)."""
    spec = _ilu.spec_from_file_location(name, ROOT / rel_path)
    mod = _ilu.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

ERP_PRIMARY_NAV_PATHS = _load_module_file(
    "erp_navigation_contract", "foms/services/common/erp_navigation_contract.py"
).ERP_PRIMARY_NAV_PATHS
fetch_session_cookie = _load_module_file(
    "ept_b8_staging_session_from_login", "tools/harness/ept_b8_staging_session_from_login.py"
).fetch_session_cookie

DEFAULT_BASE = "https://lahom-dev.up.railway.app"
BUDGETS_PATH = ROOT / "tools" / "perf" / "perf_budgets.json"
EVIDENCE_DIR = ROOT / "docs" / "harness" / "evidence"
KST = timezone(timedelta(hours=9))

ROUNDS = 7  # 판정: 첫 회 웜업 버림 → warm 표본 6 (min 은 tail 오염 면역이라 표본 6이면 충분)
# 시드는 예산의 SSOT. min 은 표본이 많을수록 그 창의 진짜 바닥(서버 최상)에 수렴한다.
SEED_ROUNDS = 13  # 첫 회 버림 → warm 표본 12(min 이 창의 최상 서버 시간에 안정 수렴)
HEALTHZ_ROUNDS = 7  # 무인증 /healthz 반복 → min = 그 창의 네트워크 베이스 RTT(델타 차감용)
SLEEP_S = 0.3
SEED_MARGIN = 0.30  # 델타 실측 + 30% 여유(상대)
SEED_SERVER_FLOOR_MS = 50  # 서버 시간은 네트워크가 없어 델타보다 덜 흔들린다 → 하한 마진도 작게
SEED_DELTA_FLOOR_MS = 80  # 델타는 값이 작아(수십~수백ms) 상대 30%가 빡빡 → 절대 하한 마진

# fragment GET 공통 헤더 (shell 요청 계약).
FRAGMENT_HEADERS = {
    "X-FOMS-ERP-SHELL": "1",
    "Accept": "text/html",
    # 실브라우저 경로(Flask-Compress 재평가 + suffix etag)를 재현하려 압축 협상 유지.
    "Accept-Encoding": "gzip, br",
}

#: 게이트가 흉내 내는 클라이언트 페르소나 = **광폭 마우스 PC**.
#:
#: 서버는 pre-paint 부트가 심는 쿠키들로 "그 기기·창이 볼 수 없는 표면"을 렌더에서
#: 뺀다(``wants_wide_only_surfaces`` / ``wants_coarse_pointer_surfaces`` /
#: ``wants_mobile_width_surfaces``). 쿠키가 없으면
#: 안전 폴백으로 **전부** 렌더하므로, 쿠키를 안 싣던 예전 봇은 데스크톱 큐 + 태블릿 칸반 +
#: 모바일 카드를 한꺼번에 받는 **실사용자에 없는 합성 최악값**을 재고 있었다
#: (실측 2026-09-11 /erp/production/dashboard: 44,121B·dTTFB 106.5ms vs 실제 PC
#: 36,893B·dTTFB 86.7ms — 20ms·16% 과대).
#:
#: 이 게이트가 재는 ``?view=fragment`` 는 셸이 이미 뜬 뒤의 탭 전환이라, 실제 클라이언트는
#: 이 시점에 항상 이 쿠키들을 갖고 있다. 쿠키 없는 첫 요청은 full document 경로이고 측정
#: 대상이 아니다.
#:
#: 커버리지 공백(의도): ``foms_ptr=fine`` 이므로 coarse 전용 표면(태블릿 칸반)은 이 패스에
#: 안 잡힌다. 예전에는 쿠키가 없어 우연히 함께 재고 있었다. 별도 페르소나 패스가 후속 과제다.
GATE_PERSONA = "pc-wide-fine"
GATE_PERSONA_COOKIES = {
    "foms_scr": "1920",  # 화면 긴 변(px) — WIDE_SURFACE_MIN_PX(992) 이상 = 데스크톱 큐 렌더
    "foms_ptr": "fine",  # 마우스 기기 — coarse 전용 표면 생략
    # 지금 창이 992 이상 — foms_ptr=fine 과 함께 광폭에서 CSS 가 끄는 모바일 v2 대시보드 표면 생략
    # (wants_mobile_width_surfaces). 탭 전환 시점의 실제 광폭 PC 는 부트가 심은 이 쿠키를 갖고 있다.
    "foms_vw": "wide",
}

#: 두 번째 패스가 흉내 내는 페르소나 = **터치 태블릿**(현장 기기).
#:
#: 주 패스가 ``foms_ptr=fine`` 이라 coarse 전용 표면(생산 칸반·시공 작업모드·AS 비교판·
#: 완료 보드·도면 창구 태블릿)이 **아무 패스에도 안 잡히는 공백**이 생겼다. 쿠키를 안 싣던
#: 예전 봇은 그것들을 "우연히" 함께 재고 있었을 뿐이라, 페르소나를 도입하면서 커버리지가
#: 줄었다(2026-09-11 Spec §1.3 에 후속 과제로 적어 둔 것을 여기서 닫는다).
#:
#: 이 패스는 **바이트만** 판정한다. latency 예산은 CI 심판석 기준으로 시드돼 있고
#: (``reconcile_seed_budget``), 페르소나마다 다시 시드하면 심판석이 둘로 갈린다. 반면
#: 바이트는 결정적이라 어느 창에서 재도 같고, coarse 표면이 부풀면 그것만으로 잡힌다.
COARSE_PERSONA = "tablet-coarse"
COARSE_PERSONA_COOKIES = {
    "foms_scr": "1180",   # 태블릿 긴 변 — 992 이상이라 광폭 표면도 함께 본다
    "foms_ptr": "coarse",  # 터치 기기 — coarse 전용 표면 렌더
    "foms_vw": "wide",  # 가로 태블릿 창 — 2026-11-14 부터 모바일 v2 표면 · PC 작업 큐가 빠진다(실기기 그대로)
}

#: coarse 패스 라운드 수. 바이트는 결정적이라 웜업 1 + 표본 1 이면 충분하다
#: (주 패스의 ROUNDS=7 을 그대로 쓰면 런 시간이 두 배가 된다).
COARSE_ROUNDS = 2


def apply_persona_cookies(session: requests.Session,
                          cookies: dict[str, str] | None = None) -> None:
    """게이트 세션의 ``Cookie`` 헤더에 페르소나 쿠키를 합친다(``run_gate``/``run_seed`` 공용).

    **쿠키 jar 에 심으면 안 된다.** 이 세션은 로그인 쿠키를 ``session.headers['Cookie']`` 로
    명시하는데, requests 는 명시된 Cookie 헤더가 있으면 jar 를 병합하지 않고 헤더를 그대로
    보낸다. 실제로 jar 방식으로 먼저 구현했다가 ``/erp/production/dashboard`` wire 가
    44,121B 로 **1바이트도 안 줄어** 드러났다(쿠키가 전송되지 않았다는 증거).

    이미 붙어 있으면 다시 붙이지 않는다(재호출 안전).

    :param session: 로그인 쿠키가 ``headers['Cookie']`` 에 실린 세션.
    :param cookies: 심을 페르소나 쿠키(기본 :data:`GATE_PERSONA_COOKIES`).
    """
    cookies = GATE_PERSONA_COOKIES if cookies is None else cookies
    header = session.headers.get("Cookie", "") or ""
    present = {c.split("=", 1)[0].strip() for c in header.split(";") if "=" in c}
    add = [f"{k}={v}" for k, v in cookies.items() if k not in present]
    if not add:
        return
    session.headers["Cookie"] = "; ".join([header.rstrip("; ")] + add) if header else "; ".join(add)


def fragment_path(primary_path: str) -> str:
    """primary 경로 → shell fragment GET 경로(``?view=fragment``).

    SSOT 의 trailing slash 를 **보존**한다. 예전 ``rstrip('/')`` 는 ``/erp/history/`` 를
    ``/erp/history`` 로 깎았고, 그 blueprint 만 ``url_prefix='/erp/history' + route('/')``
    구조라 Flask strict_slashes 가 301 을 냈다. :func:`measure_path` 는
    ``allow_redirects`` 기본값으로 리다이렉트를 따라간 뒤 TTFB 를 찍으므로 그 여분 왕복이
    측정에 통째로 섞였다(2026-08-01 실측: history dTTFB 261ms — payload 는 전 경로 중
    최소인 9KB 인데 예산은 데이터 무거운 shipment 와 동급인 290ms 로 부풀어 있었다).
    """
    return f"{primary_path}?view=fragment"


FRAGMENT_PATHS: tuple[str, ...] = tuple(fragment_path(p) for p in ERP_PRIMARY_NAV_PATHS)

#: 출고 화면은 날짜를 안 주면 "오늘" 표를 그려, 코드가 그대로여도 그날 주문 수에 따라 바이트가
#: 흔들린다(2026-12-22 실측: 0건 10,823B · 3건 13,617B). 그래서 **바이트만** 완료 주문 1건(#4025)이 있는
#: 지난 날짜로 고정해 잰다. 속도 · 304 는 오늘 화면으로 잰다 — 지난 날짜는 14일 패널 밖이라 주문을 한 번 더
#: 읽는 다른 길을 타서(+20~30ms), 그것만 재면 직원이 늘 보는 화면의 속도를 놓친다.
#: 설계서 docs/specs/2026-12-22-perf-gate-shipment-fixed-date_SPEC.md
SHIPMENT_FRAGMENT_PATH = fragment_path("/erp/shipment")
SHIPMENT_FIXED_DATE = "2026-09-01"
SHIPMENT_FIXED_PATH = f"/erp/shipment?date={SHIPMENT_FIXED_DATE}&view=fragment"
SHIPMENT_ROW_MARKER = 'id="shipment-row-'


def fixed_date_warning(measured: dict[str, Any]) -> str | None:
    """고정 날짜의 출고 표가 비었으면 경고 글. 화면이 느려진 것이 아니라 데이터가 바뀐 것이라 판정은 막지 않는다."""
    if measured["path"] != SHIPMENT_FRAGMENT_PATH or measured.get("fixed_date_rows") != 0:
        return None
    return (
        f"출고 고정 날짜({SHIPMENT_FIXED_DATE})에 주문이 없어 빈 표를 쟀습니다. "
        "staging_perf_gate.py 의 SHIPMENT_FIXED_DATE 를 주문이 있는 지난 날짜로 다시 고르세요."
    )


MEASUREMENT_DATE_CHIP_BUDGET_KEY = "/erp/measurement?date=*&view=fragment"
MEASUREMENT_DATE_CHIP_DISCOVERY_PATH = "/erp/measurement?view=fragment"
MEASUREMENT_DATE_CHIP_MAX_PATHS = 3
_MEASUREMENT_DATE_HREF_RE = re.compile(
    r"""href=['"][^'"]*/erp/measurement\?[^'"]*\bdate=(\d{4}-\d{2}-\d{2})[^'"]*['"]""",
    re.I,
)


# ---------------------------------------------------------------------------
# 순수 판정 로직 (네트워크 없이 단위 테스트 가능) — tail 내성 계약의 심장
# ---------------------------------------------------------------------------
def percentile(values: list[float], pct: float) -> float:
    """정렬 표본의 근사 백분위수(pct 0~100). 정보용(판정 미사용)."""
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = max(0, min(len(ordered) - 1, int(round((pct / 100.0) * len(ordered))) - 1))
    return float(ordered[idx])


_SERVER_TIMING_APP_RE = re.compile(r"(?:^|,)\s*app;dur=([0-9]+(?:\.[0-9]+)?)")


def parse_server_timing_app_ms(header: str | None) -> float | None:
    """``Server-Timing`` 헤더에서 ``app;dur=`` 값(ms)만 꺼낸다. 없으면 None."""
    if not header:
        return None
    m = _SERVER_TIMING_APP_RE.search(header)
    return float(m.group(1)) if m else None


def summarize_samples(warm_samples: list[dict[str, Any]]) -> dict[str, Any]:
    """warm 표본(첫 회 제외 후) → min/median/p95 TTFB·median wire/해압 bytes·render/etag 요약.

    Args:
        warm_samples: 각 원소는 ``ttfb_ms``·``bytes``(해압 후)·``wire_bytes``(전송 압축
            바이트; 부재 시 ``bytes`` 폴백)·``wire_measured``(bool; Content-Length 로 실측
            했는지)·``render_ms``(None 가능)·``etag_present``(bool)·``content_encoding``
            (str|None) 키를 갖는다.

    Returns:
        판정·리포트에 쓰는 요약 dict. **min TTFB 만 TTFB 판정에**(healthz 델타 차감 후),
        바이트 판정은 ``median_wire_bytes``(전송 압축 바이트)로. render 는 ``min_render_ms``
        로 판정(TTFB 와 동일 tail/노이즈 면역), ``max_render_ms`` 는 정보용. median/p95
        TTFB·해압 median_bytes 는 정보로만. ``wire_measured_all`` 이 False 면 일부/전부
        폴백(보수적).
    """
    ttfbs = [float(s["ttfb_ms"]) for s in warm_samples]
    byts = [int(s["bytes"]) for s in warm_samples]
    wires = [int(s.get("wire_bytes", s["bytes"])) for s in warm_samples]
    renders = [float(s["render_ms"]) for s in warm_samples if s.get("render_ms") is not None]
    servers = [float(s["server_ms"]) for s in warm_samples if s.get("server_ms") is not None]
    return {
        # 서버 처리시간 판정값(v3). 표본 전부에 헤더가 있을 때만 유효(일부 누락=옛 배포 혼재).
        "min_server_ms": int(min(servers)) if servers and len(servers) == len(warm_samples) else None,
        "min_ttfb_ms": int(min(ttfbs)) if ttfbs else 0,
        "median_ttfb_ms": int(statistics.median(ttfbs)) if ttfbs else 0,
        "p95_ttfb_ms": int(percentile(ttfbs, 95)) if ttfbs else 0,
        "max_ttfb_ms": int(max(ttfbs)) if ttfbs else 0,
        "median_bytes": int(statistics.median(byts)) if byts else 0,
        "median_wire_bytes": int(statistics.median(wires)) if wires else 0,
        "wire_measured_all": bool(warm_samples) and all(s.get("wire_measured", False) for s in warm_samples),
        "min_render_ms": int(min(renders)) if renders else None,
        "max_render_ms": int(max(renders)) if renders else None,
        "etag_present_all": bool(warm_samples) and all(s.get("etag_present") for s in warm_samples),
        "content_encoding": next((s.get("content_encoding") for s in warm_samples), None),
        "warm_count": len(warm_samples),
        # 판정 자격 검사용(judge_path) — warm 표본 전부 200 이어야 유효 측정.
        # status 미기록 표본(구버전/단위테스트 픽스처)은 자격 검사에서 제외(관용).
        "statuses": [int(s["status"]) for s in warm_samples if s.get("status") is not None],
        # 로그인 페이지도 200 이라 status 검사를 통과한다 → 별도 자격 검사.
        "login_redirected": any(s.get("login_redirect") for s in warm_samples),
    }


def delta_ttfb_ms(summary: dict[str, Any], base_ttfb_ms: int) -> int:
    """판정값 = ``ttfb_min(path) − ttfb_min(healthz)`` = 창 무관 서버+페이로드 델타.

    tail 은 min 을 못 올리므로 tail 오염 면역이고, healthz 차감이 그 창의 네트워크
    베이스 RTT(창 분산)를 상쇄한다. 음수(측정 노이즈로 path 가 base 보다 빠른 경우)는
    0 으로 바닥 처리(예산은 항상 양수 델타 기준으로 시드/판정).
    """
    return max(0, int(summary["min_ttfb_ms"]) - int(base_ttfb_ms))


def cpu_scale_factor(global_budget: dict[str, Any], calib_ms: float | None) -> float:
    """이 런의 CPU 보정 배수 = max(1, 측정 / 기준). 기준·측정이 없으면 1(보정 안 함)."""
    ref = global_budget.get("cpu_calib_ref_ms")
    if not ref or calib_ms is None or calib_ms <= 0:
        return 1.0
    return max(1.0, float(calib_ms) / float(ref))


def judge_path(
    path: str,
    summary: dict[str, Any],
    cond_304_ok: bool,
    budget: dict[str, Any],
    global_budget: dict[str, Any],
    base_ttfb_ms: int,
    cpu_scale: float = 1.0,
) -> dict[str, Any]:
    """단일 경로 판정 — **delta-min TTFB·wire bytes 만** 예산과 비교(median/p95·해압은 정보용).

    Args:
        summary: ``summarize_samples`` 결과.
        cond_304_ok: 조건부 If-None-Match 가 304 로 접혔는지.
        budget: 경로별 예산 ``{ttfb_delta_min_ms, body_bytes_max}``.
        global_budget: 전역 예산(render_ms_max·etag_required·conditional_304_required).
        base_ttfb_ms: 이 런의 healthz min TTFB(네트워크 베이스, 델타 차감 기준).

    Returns:
        판정 row(``passed`` bool + ``reasons`` 목록 + 측정/예산 값).
    """
    reasons: list[str] = []
    # 1:1 리뷰 MAJOR: status 미검사 시 302(세션만료)/500 이 bytes·ttfb 만으로
    # false-PASS 될 수 있다 — warm 표본 전부 200 이어야 판정 자격.
    bad = [s for s in (summary.get("statuses") or []) if s != 200]
    if bad:
        reasons.append(f"non-200 응답 {bad} (세션만료/서버오류 — 측정 무효)")
    if summary.get("login_redirected"):
        reasons.append("/login 리다이렉트 응답 (인증 소실 — 로그인 페이지를 잰 무효 측정)")
    delta_budget = budget.get("ttfb_delta_min_ms")
    server_budget_raw = budget.get("server_ms_min_max")
    server_budget = None if server_budget_raw is None else int(round(server_budget_raw * cpu_scale))
    min_server_ms = summary.get("min_server_ms")
    # v3: 서버 시간 예산과 측정이 둘 다 있으면 TTFB 델타는 정보용으로 내린다.
    judge_by_server = server_budget is not None and min_server_ms is not None
    p95_delta_budget = budget.get("p95_ttfb_delta_ms")
    bytes_budget = budget.get("body_bytes_max")
    delta = delta_ttfb_ms(summary, base_ttfb_ms)
    p95_delta = max(0, int(summary["p95_ttfb_ms"]) - int(base_ttfb_ms))

    if judge_by_server and min_server_ms > server_budget:
        reasons.append(
            f"server min {min_server_ms}ms > budget {server_budget}ms "
            f"(Server-Timing app;dur — 네트워크 무관 서버 처리 회귀; "
            f"기준 {server_budget_raw}ms × 기계 보정 {cpu_scale:.2f})"
        )
    if not judge_by_server and delta_budget is not None and delta > delta_budget:
        reasons.append(
            f"TTFB delta-min {delta}ms > budget {delta_budget}ms "
            f"(min {summary['min_ttfb_ms']}ms − healthz base {base_ttfb_ms}ms; 서버+페이로드 회귀)"
        )
    if p95_delta_budget is not None and p95_delta > p95_delta_budget:
        reasons.append(
            f"TTFB delta-p95 {p95_delta}ms > budget {p95_delta_budget}ms "
            f"(p95 {summary['p95_ttfb_ms']}ms − healthz base {base_ttfb_ms}ms; 날짜 이동 tail 회귀)"
        )
    if bytes_budget is not None and summary["median_wire_bytes"] > bytes_budget:
        reasons.append(
            f"wire bytes {summary['median_wire_bytes']} > budget {bytes_budget} "
            f"(전송 압축 바이트; 해압 {summary['median_bytes']})"
        )

    render_max = global_budget.get("render_ms_max")
    if render_max is not None and summary["min_render_ms"] is not None:
        if summary["min_render_ms"] > render_max:
            reasons.append(
                f"render min {summary['min_render_ms']}ms > budget {render_max}ms "
                f"(max {summary['max_render_ms']}ms; min 은 CI 노이즈 면역 — 균일 회귀만 잡음)"
            )
    if global_budget.get("etag_required") and not summary["etag_present_all"]:
        reasons.append("ETag 누락(revalidation 계약 위반)")
    if global_budget.get("conditional_304_required") and not cond_304_ok:
        reasons.append("조건부 304 실패(하트비트 경제성 회귀)")

    row = {
        "path": path,
        "delta_ttfb_ms": delta,
        "budget_delta_ttfb_ms": delta_budget,
        "min_server_ms": min_server_ms,
        "budget_server_ms": server_budget,
        "budget_server_ms_raw": server_budget_raw,
        "cpu_scale": round(cpu_scale, 3),
        "judged_by": "server" if judge_by_server else "ttfb_delta",
        "p95_ttfb_delta_ms": p95_delta,
        "budget_p95_ttfb_delta_ms": p95_delta_budget,
        "min_ttfb_ms": summary["min_ttfb_ms"],
        "base_ttfb_ms": base_ttfb_ms,
        "median_ttfb_ms": summary["median_ttfb_ms"],  # 정보용
        "p95_ttfb_ms": summary["p95_ttfb_ms"],  # 정보용
        "median_wire_bytes": summary["median_wire_bytes"],  # 판정값(전송 압축 바이트)
        "median_bytes": summary["median_bytes"],  # 정보용(해압 후 바이트)
        "budget_bytes": bytes_budget,
        "min_render_ms": summary["min_render_ms"],  # render 판정값(노이즈 면역)
        "max_render_ms": summary["max_render_ms"],  # 정보용(단일 슬로우 샘플 노출)
        "cond_304": cond_304_ok,
        "passed": not reasons,
        "reasons": reasons,
    }
    # Content-Length 부재로 폴백된 경우: 폴백=해압값이라 과대추정=보수적(오탐 안전측)이므로
    # FAIL 시키지 않고 경고성 플래그로만 표시(reasons 미추가).
    if not summary["wire_measured_all"]:
        row["wire_degraded"] = True
    return row


def seed_budget(
    summary: dict[str, Any],
    base_ttfb_ms: int,
    margin: float = SEED_MARGIN,
    floor_ms: int = SEED_DELTA_FLOOR_MS,
) -> dict[str, int]:
    """실측 요약 → 경로별 예산. ``--seed`` 모드에서만 사용.

    델타 예산 = ``max(delta*(1+margin), delta+floor_ms)``. 델타는 값이 작아(수십~수백ms)
    상대 마진만으로는 빡빡하므로 절대 하한 마진(floor_ms)을 함께 적용한다.
    bytes 는 결정적이라 median wire(전송 압축 바이트)×(1+margin).
    """
    delta = delta_ttfb_ms(summary, base_ttfb_ms)
    delta_budget = max(int(round(delta * (1 + margin))), delta + floor_ms)
    out = {
        "ttfb_delta_min_ms": delta_budget,
        "body_bytes_max": int(round(summary["median_wire_bytes"] * (1 + margin))),
    }
    server = summary.get("min_server_ms")
    if server is not None:
        out["server_ms_min_max"] = max(int(round(server * (1 + margin))), server + SEED_SERVER_FLOOR_MS)
    return out


def reconcile_seed_budget(
    new_budget: dict[str, int], old_budget: dict[str, Any], on_ci: bool
) -> tuple[dict[str, int], bool]:
    """로컬 seed 는 CI 심판석 TTFB 예산을 보존하고 bytes 만 재시드한다.

    TTFB 예산(ttfb_delta_min_ms)의 관측 기준은 CI 러너다. 로컬 머신에서 --seed 를
    돌리면 로컬 네트워크/CPU 측정값이 CI 심판석 예산을 오염(엄격화/완화)시켜 CI 가
    오탐/누락한다(실증: b10dd728 history 276→198 오염). on_ci=False 이고 이전 예산에
    ttfb 값이 있으면 그 값을 보존한다(bytes 는 결정적이라 항상 재시드). on_ci=True(심판석)
    이거나 이전 ttfb 예산이 없으면(최초 부트스트랩) 새 측정값을 그대로 쓴다.

    Returns:
        (병합된 예산, ttfb_보존_여부).
    """
    merged = dict(new_budget)
    preserved = False
    if not on_ci and old_budget.get("ttfb_delta_min_ms") is not None:
        merged["ttfb_delta_min_ms"] = old_budget["ttfb_delta_min_ms"]
        preserved = True
    return merged, preserved


# ---------------------------------------------------------------------------
# 측정 (네트워크) — 재시도 포함
# ---------------------------------------------------------------------------
def _get_with_retry(session: requests.Session, url: str, headers: dict[str, str]) -> requests.Response:
    """fragment GET — 네트워크 예외/5xx 1회 재시도."""
    for attempt in range(2):
        try:
            resp = session.get(url, headers=headers, timeout=120)
            if resp.status_code >= 500 and attempt == 0:
                time.sleep(0.5)
                continue
            return resp
        except requests.RequestException:
            if attempt == 0:
                time.sleep(0.5)
                continue
            raise
    return resp  # pragma: no cover


def measure_path(session: requests.Session, base: str, path: str, rounds: int = ROUNDS) -> dict[str, Any]:
    """한 경로를 rounds 회 측정(첫 회 웜업 버림) + 조건부 304 계약 확인."""
    url = base.rstrip("/") + path
    samples: list[dict[str, Any]] = []
    fixed_date_rows: int | None = None
    for i in range(rounds):
        t0 = time.perf_counter()
        resp = _get_with_retry(session, url, FRAGMENT_HEADERS)
        t_headers = time.perf_counter()
        body = resp.content  # requests 자동 해압 → len 은 해압 후 바이트(wire 아님)
        t_total = time.perf_counter()
        if path == SHIPMENT_FIXED_PATH and resp.status_code == 200:
            fixed_date_rows = body.count(SHIPMENT_ROW_MARKER.encode())
        # 실사용 다운로드 비용 = 전송(wire, 압축) 바이트. requests 는 본문을 해압해도
        # 수신 원본 헤더 Content-Length(=압축 wire 크기)를 유지한다. 청크 응답 등으로
        # 부재하면 해압 len 폴백(과대추정=보수적) + 플래그로 신뢰도 저하만 표시.
        cl = resp.headers.get("Content-Length")
        wire_bytes = int(cl) if (cl is not None and cl.isdigit()) else len(body)
        wire_measured = bool(cl is not None and cl.isdigit())
        render = resp.headers.get("X-FOMS-EPT-B7-RENDER-MS")
        server_ms = parse_server_timing_app_ms(resp.headers.get("Server-Timing"))
        samples.append({
            "round": i + 1,
            "status": resp.status_code,
            "ttfb_ms": round((t_headers - t0) * 1000),
            "total_ms": round((t_total - t0) * 1000),
            "bytes": len(body),
            "wire_bytes": wire_bytes,
            "wire_measured": wire_measured,
            "render_ms": float(render) if render not in (None, "") else None,
            "server_ms": server_ms,
            "content_encoding": resp.headers.get("Content-Encoding"),
            "etag_present": bool(resp.headers.get("ETag")),
            # 세션이 죽으면 fragment GET 은 /login 으로 리다이렉트되고 requests 가 그것을
            # 따라가 status 200(로그인 페이지)이 된다 → status 검사만으로는 무효 측정을
            # 못 걸러 로그인 페이지 바이트가 성능 수치로 보고된다(2026-07-28 실사고).
            "login_redirect": "/login" in (resp.url or ""),
        })
        time.sleep(SLEEP_S)
    warm = samples[1:] if len(samples) > 1 else samples
    cond_304_ok = _check_conditional_304(session, url)
    return {
        "path": path,
        "samples": samples,
        "warm": warm,
        "cond_304_ok": cond_304_ok,
        "fixed_date_rows": fixed_date_rows,
    }


def measure_fragment(session: requests.Session, base: str, path: str, rounds: int = ROUNDS) -> dict[str, Any]:
    """:func:`measure_path` + 출고 화면이면 바이트를 고정 날짜 화면의 값으로 바꿔 담는다.

    고정 날짜 측정이 무효(비 200 · 로그인 페이지)면 그 표시도 함께 옮겨, 엉뚱한 바이트로 통과하지 않게 한다.
    """
    measured = measure_path(session, base, path, rounds=rounds)
    if path != SHIPMENT_FRAGMENT_PATH:
        return measured
    fixed = measure_path(session, base, SHIPMENT_FIXED_PATH, rounds=COARSE_ROUNDS)
    source = fixed["warm"][-1]
    for sample in measured["warm"]:
        sample.update({key: source[key] for key in ("bytes", "wire_bytes", "wire_measured")})
        if source["status"] != 200:
            sample["status"] = source["status"]
        sample["login_redirect"] = sample["login_redirect"] or source["login_redirect"]
    measured["fixed_date_rows"] = fixed["fixed_date_rows"]
    return measured


def measure_healthz_base(session: requests.Session, base: str, rounds: int = HEALTHZ_ROUNDS) -> int:
    """무인증 ``GET {base}/healthz`` 를 rounds 회 → min TTFB = 그 창의 네트워크 베이스 RTT.

    healthz 는 DB·세션·인증을 건드리지 않는 순수 liveness(무거운 서버 작업 0)라, 그
    min 은 "이 창에서 왕복만으로 드는 최소 시간"에 수렴한다. 경로 min 에서 이 값을 빼면
    시간대별 베이스 RTT 변동(창 분산)이 상쇄돼 서버+페이로드 순수 델타가 남는다.
    """
    url = base.rstrip("/") + "/healthz"
    ttfbs: list[float] = []
    for _ in range(rounds):
        t0 = time.perf_counter()
        resp = _get_with_retry(session, url, {"Accept": "application/json"})
        _ = resp.content  # 본문 소비(측정 방법을 경로 측정과 동일하게 맞춤)
        ttfbs.append((time.perf_counter() - t0) * 1000)
        time.sleep(SLEEP_S)
    return int(min(ttfbs)) if ttfbs else 0


def measure_cpu_calib(session: requests.Session, base: str, rounds: int = HEALTHZ_ROUNDS) -> float | None:
    """로그인 ``GET {base}/healthz/cpu`` 를 rounds 회 → ``cpu_ms`` min. 실패(옛 배포 404 등)면 None."""
    url = base.rstrip("/") + "/healthz/cpu"
    values: list[float] = []
    for _ in range(rounds):
        try:
            resp = session.get(url, headers={"Accept": "application/json"}, timeout=30)
            if resp.status_code != 200:
                return None
            values.append(float(resp.json()["data"]["cpu_ms"]))
        except (requests.RequestException, ValueError, KeyError, TypeError):
            return None
        time.sleep(SLEEP_S)
    return min(values) if values else None


def measurement_date_fragment_path(date_str: str) -> str:
    """날짜칩 클릭 경로를 shell fragment 측정 경로로 정규화."""
    return f"/erp/measurement?date={date_str}&view=fragment"


def discover_measurement_date_chip_paths(
    session: requests.Session,
    base: str,
    *,
    max_paths: int = MEASUREMENT_DATE_CHIP_MAX_PATHS,
) -> tuple[str, ...]:
    """실측 대시보드에서 실제 날짜칩 링크를 찾아 날짜 이동 hot path 로 측정한다."""
    url = base.rstrip("/") + MEASUREMENT_DATE_CHIP_DISCOVERY_PATH
    resp = _get_with_retry(session, url, FRAGMENT_HEADERS)
    if resp.status_code != 200:
        return ()
    text = html.unescape(resp.text or "")
    paths: list[str] = []
    seen: set[str] = set()
    for match in _MEASUREMENT_DATE_HREF_RE.finditer(text):
        date_str = match.group(1)
        if date_str in seen:
            continue
        seen.add(date_str)
        paths.append(measurement_date_fragment_path(date_str))
        if len(paths) >= max_paths:
            break
    return tuple(paths)


def _check_conditional_304(session: requests.Session, url: str) -> bool:
    """1회 ETag 에코(If-None-Match) → 304 여부(하트비트 경제성 회귀 감시)."""
    warm_resp = _get_with_retry(session, url, FRAGMENT_HEADERS)
    etag = warm_resp.headers.get("ETag")
    if not etag:
        return False
    headers = dict(FRAGMENT_HEADERS)
    headers["If-None-Match"] = etag
    cond = _get_with_retry(session, url, headers)
    return cond.status_code == 304


# ---------------------------------------------------------------------------
# 오케스트레이션
# ---------------------------------------------------------------------------
def run_gate(base: str, user: str, password: str, budgets: dict[str, Any]) -> dict[str, Any]:
    """로그인 → 9경로 측정 → 판정. 측정+판정 결과 dict 반환(exit code 는 caller)."""
    cookie, _ = fetch_session_cookie(base, user, password)
    session = requests.Session()
    session.headers["Cookie"] = cookie
    apply_persona_cookies(session)
    global_budget = budgets.get("_global", {})
    path_budgets = budgets.get("paths", {})
    # 창 무관 판정의 핵심: 런 시작 시 그 창의 네트워크 베이스 RTT 를 확정한다.
    base_ttfb_ms = measure_healthz_base(session, base)
    cpu_calib_ms = measure_cpu_calib(session, base)
    cpu_scale = cpu_scale_factor(global_budget, cpu_calib_ms)

    rows: list[dict[str, Any]] = []
    raw: list[dict[str, Any]] = []
    path_plan: list[tuple[str, dict[str, Any]]] = [
        (path, path_budgets.get(path, {})) for path in FRAGMENT_PATHS
    ]
    for path in discover_measurement_date_chip_paths(session, base):
        path_plan.append((path, path_budgets.get(MEASUREMENT_DATE_CHIP_BUDGET_KEY, {})))

    for path, budget in path_plan:
        measured = measure_fragment(session, base, path)
        raw.append(measured)
        summary = summarize_samples(measured["warm"])
        row = judge_path(path, summary, measured["cond_304_ok"], budget, global_budget, base_ttfb_ms, cpu_scale)
        # 재측정 방어(v2 에선 발동 확률 낮음): delta "만" 위반이면 1회 재측정 후 재판정.
        # min 은 tail 면역이라 이제 tail 뭉침으로는 거의 안 뚫리지만, 순간적 서버 hiccup
        # (경로 min 이 그 창에서만 높음)을 걸러낸다. bytes/ETag/304 위반은 결정적이라 재측정 없음.
        ttfb_only = row["reasons"] and all(("TTFB" in r) or r.startswith("server min") for r in row["reasons"])
        if not row["passed"] and ttfb_only:
            time.sleep(2.0)
            remeasured = measure_fragment(session, base, path)
            resummary = summarize_samples(remeasured["warm"])
            if (
                resummary["min_ttfb_ms"] < summary["min_ttfb_ms"]
                or resummary["p95_ttfb_ms"] < summary["p95_ttfb_ms"]
                or (resummary.get("min_server_ms") or 0) < (summary.get("min_server_ms") or 0)
            ):
                raw.append(remeasured)
                summary = resummary
                row = judge_path(
                    path, summary, remeasured["cond_304_ok"], budget, global_budget, base_ttfb_ms, cpu_scale
                )
                row["retried"] = True
        row["_summary"] = summary
        rows.append(row)

    # coarse 전용 표면 커버리지 — 주 패스가 fine 이라 이 패스가 없으면 아무도 안 잰다.
    coarse_rows = run_coarse_pass(base, cookie, budgets)
    ok = all(r["passed"] for r in rows) and all(r["passed"] for r in coarse_rows)
    return {
        "base": base,
        "ok": ok,
        "coarse_persona": COARSE_PERSONA,
        "coarse_rows": coarse_rows,
        # 페르소나가 바뀌면 수치가 통째로 이동한다 — 과거 evidence 와 비교할 때 필수 축.
        "persona": GATE_PERSONA,
        "persona_cookies": dict(GATE_PERSONA_COOKIES),
        "base_ttfb_ms": base_ttfb_ms,
        "cpu_calib_ms": cpu_calib_ms,
        "cpu_scale": cpu_scale,
        "rows": rows,
        "raw": raw,
        "warnings": list(dict.fromkeys(w for w in map(fixed_date_warning, raw) if w)),
    }


def judge_coarse_bytes(path: str, summary: dict[str, Any],
                       budget: dict[str, Any]) -> dict[str, Any]:
    """coarse 패스 판정 — **바이트만** 본다(latency 는 주 패스가 심판석 기준으로 맡는다).

    Args:
        path: fragment 경로.
        summary: :func:`summarize_samples` 결과.
        budget: ``{body_bytes_max}``. 없으면 판정하지 않고 통과시킨다(첫 도입 시 시드 전).

    Returns:
        판정 row. 예산이 없으면 ``budget_missing`` 을 달아 표에 드러낸다 — 조용히 통과하면
        "재고 있다"고 착각한 채 실제로는 아무 것도 안 잡는 상태가 된다.
    """
    wire = int(summary["median_wire_bytes"])
    limit = budget.get("body_bytes_max")
    if limit is None:
        return {"path": path, "passed": True, "budget_missing": True,
                "wire_bytes": wire, "body_bytes_max": None, "reasons": []}
    passed = wire <= int(limit)
    reasons = [] if passed else [f"wire {wire}B > budget {int(limit)}B (coarse 표면 회귀)"]
    return {"path": path, "passed": passed, "budget_missing": False,
            "wire_bytes": wire, "body_bytes_max": int(limit), "reasons": reasons}


def run_coarse_pass(base: str, cookie: str, budgets: dict[str, Any]) -> list[dict[str, Any]]:
    """터치 태블릿 페르소나로 한 바퀴 더 돌아 **바이트만** 판정한다.

    주 패스가 ``foms_ptr=fine`` 이라 coarse 전용 표면이 어느 패스에도 안 잡히는 공백이
    생겼다(:data:`COARSE_PERSONA` 참조). 이 패스가 그 공백을 닫는다.

    세션을 새로 만든다 — :func:`apply_persona_cookies` 는 이미 있는 쿠키를 덮지 않으므로
    같은 세션에 두 페르소나를 실을 수 없다.

    Args:
        base: 스테이징 origin.
        cookie: 로그인 쿠키 문자열(주 패스와 같은 것을 재사용).
        budgets: 예산 dict. coarse 예산은 ``budgets["coarse_paths"]`` 아래.

    Returns:
        경로별 판정 row 목록.
    """
    session = requests.Session()
    session.headers["Cookie"] = cookie
    apply_persona_cookies(session, COARSE_PERSONA_COOKIES)
    coarse_budgets = budgets.get("coarse_paths") or {}
    rows: list[dict[str, Any]] = []
    for path in FRAGMENT_PATHS:
        measured = measure_fragment(session, base, path, rounds=COARSE_ROUNDS)
        summary = summarize_samples(measured["warm"])
        rows.append(judge_coarse_bytes(path, summary, coarse_budgets.get(path, {})))
    return rows


def render_coarse_table(rows: list[dict[str, Any]]) -> str:
    """coarse 패스 표(경로|wire|budget|판정)."""
    cookie_desc = " ".join(f"{k}={v}" for k, v in COARSE_PERSONA_COOKIES.items())
    lines = [
        "",
        f"[coarse 패스] persona: {COARSE_PERSONA} ({cookie_desc}) — 바이트만 판정",
        f"{'PATH':<40} {'wire':>8} {'budget':>8} {'RESULT':>6}",
        "-" * 66,
    ]
    for row in rows:
        limit = "-" if row["body_bytes_max"] is None else str(row["body_bytes_max"])
        result = "SEED?" if row.get("budget_missing") else ("PASS" if row["passed"] else "FAIL")
        lines.append(f"{row['path']:<40} {row['wire_bytes']:>8} {limit:>8} {result:>6}")
        for reason in row["reasons"]:
            lines.append(f"    ↳ {reason}")
    return "\n".join(lines)


def run_seed(base: str, user: str, password: str, prev: dict[str, Any]) -> dict[str, Any]:
    """--seed: 델타 실측 + 마진으로 budgets 갱신(v2 스키마, 전역 예산은 보존/기본값)."""
    cookie, _ = fetch_session_cookie(base, user, password)
    session = requests.Session()
    session.headers["Cookie"] = cookie
    apply_persona_cookies(session)
    base_ttfb_ms = measure_healthz_base(session, base, rounds=SEED_ROUNDS)
    paths: dict[str, Any] = {}
    prev_paths = prev.get("paths", {})
    loosened: list[str] = []
    preserved_paths: list[str] = []
    on_ci = _is_ci()
    for path in FRAGMENT_PATHS:
        measured = measure_fragment(session, base, path, rounds=SEED_ROUNDS)
        if warning := fixed_date_warning(measured):
            print(f"[perf-gate][WARN] {warning}")
        summary = summarize_samples(measured["warm"])
        new_budget = seed_budget(summary, base_ttfb_ms)
        old_budget = prev_paths.get(path) or {}
        new_budget, preserved = reconcile_seed_budget(new_budget, old_budget, on_ci)
        if preserved:
            preserved_paths.append(path)
        for k in ("ttfb_delta_min_ms", "body_bytes_max", "server_ms_min_max"):
            if old_budget.get(k) is not None and new_budget.get(k) is not None and new_budget[k] > old_budget[k]:
                loosened.append(f"{path} {k}: {old_budget[k]} -> {new_budget[k]}")
        paths[path] = new_budget
    # coarse 패스 바이트 예산도 같은 시드에서 만든다 — 따로 시드하면 두 패스의 기준 창이
    # 갈려 한쪽만 헐거워진다. 바이트는 결정적이라 로컬 시드로도 유효하다.
    coarse_session = requests.Session()
    coarse_session.headers["Cookie"] = cookie
    apply_persona_cookies(coarse_session, COARSE_PERSONA_COOKIES)
    coarse_paths: dict[str, Any] = {}
    prev_coarse = prev.get("coarse_paths") or {}
    for path in FRAGMENT_PATHS:
        measured = measure_fragment(coarse_session, base, path, rounds=COARSE_ROUNDS)
        summary = summarize_samples(measured["warm"])
        new_bytes = int(round(summary["median_wire_bytes"] * (1 + SEED_MARGIN)))
        old_bytes = (prev_coarse.get(path) or {}).get("body_bytes_max")
        if old_bytes is not None and new_bytes > old_bytes:
            loosened.append(f"[coarse] {path} body_bytes_max: {old_bytes} -> {new_bytes}")
        coarse_paths[path] = {"body_bytes_max": new_bytes}

    if loosened:
        # 예산 완화(느려짐 수용)는 실수로 일어나면 게이트 무력화 — 명시 확인 강제.
        print("[perf-gate][WARN] --seed 가 기존 예산을 완화합니다(의도된 성능 변화인지 diff 리뷰 필수):")
        for line in loosened:
            print(f"  - {line}")
    if preserved_paths:
        print("[perf-gate][NOTE] 로컬 --seed: TTFB 예산은 CI 심판석 값 보존(bytes 만 재시드). "
              "ttfb 갱신은 CI(GITHUB_ACTIONS=true)에서만 반영:")
        for p in preserved_paths:
            print(f"  - {p}")
    for path, old_budget in prev_paths.items():
        if path not in paths:
            paths[path] = old_budget
    prev_global = prev.get("_global") or {}
    return {
        "coarse_paths": coarse_paths,
        "_comment": (
            "스테이징 성능 게이트 예산 v2(SSOT: tools/perf/staging_perf_gate.py). "
            "판정값 ttfb_delta_min_ms = min(warm path TTFB) − min(healthz TTFB): "
            "min 은 tail(2~9s) 오염 면역, healthz 델타는 시간대별 베이스 RTT(창 분산)를 상쇄한다. "
            "body_bytes_max = 전송(wire, 압축) 바이트 상한(실사용 다운로드 비용; 해압은 정보용, 결정적 min 성격). "
            "정밀 서버 회귀는 render_ms_max·bytes·쿼리 계약이 잡는다. "
            "--seed 는 의도된 성능 변화 때만 실행하고 diff 를 리뷰한다."
        ),
        "_global": {
            "schema": 2,
            "render_ms_max": prev_global.get("render_ms_max", 500),
            "etag_required": prev_global.get("etag_required", True),
            "conditional_304_required": prev_global.get("conditional_304_required", True),
        },
        "paths": paths,
    }


def load_budgets(path: Path = BUDGETS_PATH) -> dict[str, Any]:
    """budgets 파일 로드(없으면 빈 스키마)."""
    if not path.exists():
        return {"_global": {}, "paths": {}}
    return json.loads(path.read_text(encoding="utf-8"))


def save_budgets(budgets: dict[str, Any], path: Path = BUDGETS_PATH) -> None:
    """budgets 파일 저장(정렬된 JSON, UTF-8)."""
    path.write_text(json.dumps(budgets, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def archive_result(result: dict[str, Any], keep: int = 20) -> Path:
    """판정 결과를 evidence 로 아카이브(최근 ``keep`` 개만 유지 — 무한 누적 방지)."""
    EVIDENCE_DIR.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(KST).strftime("%Y-%m-%dT%H%M%S")
    fp = EVIDENCE_DIR / f"perf-gate-{ts}.json"
    fp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    old = sorted(EVIDENCE_DIR.glob("perf-gate-*.json"))[:-keep]
    for stale in old:
        try:
            stale.unlink()
        except OSError:
            pass
    return fp


def render_table(rows: list[dict[str, Any]], base_ttfb_ms: int | None = None) -> str:
    """판정 표(경로|dTTFB|budget|min|medTTFB|p95|wire|budget|raw|304|판정) 텍스트.

    dTTFB(delta-min) = min(path) − healthz base 가 판정값. medTTFB·p95 는 정보용.
    wire = median 전송(압축) 바이트 = 바이트 판정값. raw = median 해압 바이트(정보용).
    """
    header = (
        f"{'PATH':<40} {'dTTFB':>6} {'budget':>7} {'min':>6} "
        f"{'medTTFB':>8} {'p95':>6} {'srv':>5} {'budget':>6} "
        f"{'wire':>8} {'budget':>8} {'raw':>8} {'304':>4} {'RESULT':>6}"
    )
    lines: list[str] = []
    # 페르소나를 안 찍으면 수치가 왜 이동했는지 표만 보고는 알 수 없다.
    cookie_desc = " ".join(f"{k}={v}" for k, v in GATE_PERSONA_COOKIES.items())
    lines.append(f"persona: {GATE_PERSONA} ({cookie_desc}) — 서버가 이 기기에 보이는 표면만 렌더")
    if base_ttfb_ms is not None:
        lines.append(
            f"healthz base(min TTFB): {base_ttfb_ms}ms  "
            f"|  판정값 dTTFB = min(path) − base (창 무관 서버+페이로드 델타)"
        )
        lines.append(
            "바이트 판정값 = wire(전송 압축 바이트) = 실사용 다운로드 비용. raw = 해압 바이트(정보용). "
            f"출고 화면의 바이트는 고정 날짜({SHIPMENT_FIXED_DATE})로 잰 값이다."
        )
        lines.append(
            "srv = Server-Timing app;dur min(서버 처리시간). srv 예산이 있으면 srv 로 판정하고 dTTFB 는 정보용."
        )
        lines.append("")
    lines.extend([header, "-" * len(header)])
    for r in rows:
        lines.append(
            f"{r['path']:<40} {r['delta_ttfb_ms']:>6} {str(r['budget_delta_ttfb_ms']):>7} "
            f"{r['min_ttfb_ms']:>6} {r['median_ttfb_ms']:>8} {r['p95_ttfb_ms']:>6} "
            f"{str(r.get('min_server_ms', '-')):>5} {str(r.get('budget_server_ms', '-')):>6} "
            f"{r['median_wire_bytes']:>8} {str(r['budget_bytes']):>8} {r['median_bytes']:>8} "
            f"{('OK' if r['cond_304'] else 'NO'):>4} {('PASS' if r['passed'] else 'FAIL'):>6}"
        )
        if r.get("wire_degraded"):
            lines.append("    ↳ wire 측정 폴백(Content-Length 부재 — 해압값 사용, 보수적)")
        for reason in r["reasons"]:
            lines.append(f"    ↳ {reason}")
    return "\n".join(lines)


def _is_ci() -> bool:
    """GitHub Actions/CI 러너 여부 — TTFB 예산 시드의 심판석 자격 판별."""
    return os.environ.get("GITHUB_ACTIONS") == "true" or os.environ.get("CI") == "true"


def gate_exit_code(ok: bool, advisory: bool) -> int:
    """판정 결과 → exit code. advisory 면 예산 초과(ok=False)여도 0(비블로킹 조기 신호),
    아니면 초과 시 1(블로킹). 크리덴셜/네트워크 실패(exit 2)는 caller 가 별도 처리."""
    if ok:
        return 0
    return 0 if advisory else 1


def emit_advisory_annotations(result: dict[str, Any]) -> None:
    """예산 초과를 job fail 대신 GitHub 경고 어노테이션 + step summary 로 방출(비블로킹).

    초과 경로마다 ``::warning::perf-gate ADVISORY: <path> <reasons>`` 를 stdout 에 찍고,
    $GITHUB_STEP_SUMMARY 파일이 있으면 초과 경로 markdown 표를 append 한다(없으면 스킵).
    """
    failed = [r for r in result.get("rows", []) if not r["passed"]]
    for row in failed:
        reason = "; ".join(row["reasons"])
        print(f"::warning::perf-gate ADVISORY: {row['path']} {reason}")
    summary_path = os.environ.get("GITHUB_STEP_SUMMARY")
    if not summary_path:
        return
    lines = [
        "",
        "### perf-gate ADVISORY (비블로킹 조기 신호 — 예산 초과는 별도 커밋으로 재시드/근본수정)",
        "",
        "| path | reason |",
        "| --- | --- |",
    ]
    for row in failed:
        lines.append(f"| {row['path']} | {'; '.join(row['reasons'])} |")
    with open(summary_path, "a", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


def _credentials() -> tuple[str, str] | None:
    """env 크리덴셜 읽기(없으면 None)."""
    user = os.environ.get("FOMS_STAGING_USERNAME", "").strip()
    pw = os.environ.get("FOMS_STAGING_PASSWORD", "")
    if not user or not pw:
        return None
    return user, pw


def main() -> int:
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    except Exception:
        pass  # Win 콘솔 cp949에서 표 문자('↳') 출력 크래시 방지 — perf_scan.py 동일 관례.
    parser = argparse.ArgumentParser(description="FOMS 스테이징 성능 게이트 봇.")
    parser.add_argument("--base", default=DEFAULT_BASE, help="스테이징 origin")
    parser.add_argument("--seed", action="store_true", help="현 측정값+30%% 마진으로 budgets 갱신")
    parser.add_argument("--json", action="store_true", help="JSON 출력")
    parser.add_argument("--advisory", action="store_true", help="예산 초과를 job fail 대신 경고로 — 비블로킹 조기 신호")
    args = parser.parse_args()

    creds = _credentials()
    if creds is None:
        print(
            "SKIP: FOMS_STAGING_USERNAME/FOMS_STAGING_PASSWORD 미설정 → 게이트 스킵(실패 아님, exit 2).",
            file=sys.stderr,
        )
        return 2
    user, pw = creds

    try:
        if args.seed:
            budgets = run_seed(args.base, user, pw, load_budgets())
            save_budgets(budgets)
            print(f"[SEED] budgets 갱신: {BUDGETS_PATH}")
            if args.json:
                print(json.dumps(budgets, ensure_ascii=False, indent=2))
            else:
                for path, b in budgets["paths"].items():
                    print(f"  {path:<40} dTTFB<={b['ttfb_delta_min_ms']}ms bytes<={b['body_bytes_max']}")
            return 0

        result = run_gate(args.base, user, pw, load_budgets())
    except (RuntimeError, requests.RequestException) as exc:
        print(f"SKIP: 로그인/네트워크 실패 → {exc}", file=sys.stderr)
        return 2

    fp = archive_result(result)
    for warning in result["warnings"]:
        # stderr — --json 출력을 깨지 않는다. Actions 는 stderr 의 ::warning:: 도 어노테이션으로 띄운다.
        print(f"::warning::perf-gate: {warning}", file=sys.stderr)
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"cpu calib: {result.get('cpu_calib_ms')}ms  scale x{result.get('cpu_scale', 1.0):.2f} (srv 예산에 곱함)")
        print(render_table(result["rows"], result.get("base_ttfb_ms")))
        if result.get("coarse_rows"):
            print(render_coarse_table(result["coarse_rows"]))
        print(f"\nevidence: {fp}")
        print("RESULT: " + ("PASS" if result["ok"] else "FAIL"))
    if not result["ok"] and args.advisory:
        emit_advisory_annotations(result)
    return gate_exit_code(result["ok"], args.advisory)


if __name__ == "__main__":
    raise SystemExit(main())
