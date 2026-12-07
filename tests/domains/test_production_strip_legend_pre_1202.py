"""띠 아래 색 설명에 '실측 전' 넣기(사장님 2026-12-02 답 219, 글자 그대로 "띠 아래 색 설명에 '실측 전' 넣기").

답 201 로 '실측 전' 줄만 있는 날의 띠 막대에 연한 조각(``rect.is-m`` = ``--fph-wait-50``)이 생겼는데, 태블릿 띠 맨 아래 색 설명 줄
(.fph-lg — "완료 · 작업 중 · 미정 · 안 온 도면")에는 그 색이 없었다 → 끝에 같은 색 점 + "실측 전"을 하나 더.
색은 막대 조각과 같은 토큰, 글자 크기 · 칸 꼴은 그대로(칸이 좁으면 칸 사이에서만 꺾인다 — flex-wrap, 낱칸은 nowrap).
home.css 핀 20261207asc.

대조군: PC · 폰 띠는 설명 줄이 없다(그대로 — test_production_flow_c2_screen 이 옛 원문과 바이트로 견준다), 설명 줄 앞 네 칸 그대로.
이름은 모두 지어낸 값이다.
"""
from __future__ import annotations

import re
from pathlib import Path

from tests.domains.test_production_flow_c2_screen import _seed_strip, _strip
from tests.domains.test_production_multi_holder_board import cohort  # noqa: F401
from tests.domains.test_production_multi_parts import _get, _tablet, _user

ROOT = Path(__file__).resolve().parents[2]
HOME = "/erp/production/home"
HOME_CSS = (ROOT / "static/css/contexts/production/home.css").read_text(encoding="utf-8").replace("\r\n", "\n")
STYLES = (ROOT / "templates/production/partials/home_styles.html").read_text(encoding="utf-8")
FOUR = ('<span><i class="is-f"></i>완료</span><span><i class="is-p"></i>작업 중</span>'
        '<span><i class="is-w"></i>미정</span><span><i class="is-x"></i>안 온 도면</span>')


def test_tablet_legend_ends_with_pre_measure_swatch(client, cohort):
    _seed_strip()
    _tablet(client, _user("최보기"))
    legend = re.search(r'<p class="fph-lg" aria-hidden="true">(.*?)</p>', _strip(_get(client, HOME)), re.S).group(1)
    assert legend == FOUR + '<span><i class="is-m"></i>실측 전</span>'  # 옛: 앞 네 칸만


def test_pre_measure_swatch_uses_the_bar_piece_token():
    swatch = re.search(r"\n\.fph-lg \.is-m \{ background: ([^;]+); \}", HOME_CSS).group(1)
    piece = re.search(r"\n\.fph-sd__bar rect\.is-m \{ fill: ([^;]+); \}", HOME_CSS).group(1)
    assert swatch == piece == "var(--fph-wait-50)"  # 설명 칸 색 = 막대 연한 조각 색(새 색 없음)
    assert "css/contexts/production/home.css') }}?v=20261207asc" in STYLES


def test_control_legend_box_keeps_wrap_and_font():
    """대조군: 설명 줄 칸 꼴 그대로 — 좁으면 칸 사이에서만 꺾이고(겹치지 않게) 글자는 줄이지 않는다."""
    lg = re.search(r"\n\.fph-lg \{([^}]*)\}", HOME_CSS).group(1)
    for piece in ("flex-wrap: wrap;", "gap: 2px 12px;", "font-size: calc(12px * var(--foms-fs, 1));", "line-height: 1.25;"):
        assert piece in lg, piece
    assert ".fph-lg span { display: inline-flex; align-items: center; gap: 5px; white-space: nowrap; }" in HOME_CSS
