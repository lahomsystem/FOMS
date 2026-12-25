"""채널톡 안에서 여는 작은 창."""

from __future__ import annotations

import logging

from flask import current_app, make_response, render_template, send_from_directory
from sqlalchemy.exc import SQLAlchemyError

from foms.areas.assistant.service.graft_settings import actions_on, evidence_on
from foms.areas.assistant.service.settings import read_settings
from foms.core.db import get_db
from foms.core.settings import env_text

logger = logging.getLogger("foms.web.cs_draft_wam")
APP_ID_ENV = "CS_WAM_APP_ID"


def _graft_switches() -> tuple[bool, bool]:
    """(근거 줄, 할 일 제안) 관리 칸 값 — 설정 한 줄 읽기(읽기 트랜잭션은 닫는다).

    읽기가 DB 오류로 실패하면 (끔, 끔) — 틀이 지금과 같게 그려진다(500 대신 · 경고 로그엔 코드만).
    """
    session = get_db()
    try:
        cfg = read_settings(session, log=False)
    except SQLAlchemyError as exc:
        session.rollback()
        logger.warning("[CS 작은 창] 접목 관리 칸 읽기 실패 — 끔으로 그림 code=%s", type(exc).__name__)
        return False, False
    session.rollback()
    return evidence_on(cfg), actions_on(cfg)


def cs_draft_wam():
    """빈 틀 — 앱 id 와 접목 관리 칸 켬 여부만 싣는다(글 · 차례 · 사람 정보 없음). 캐시하지 않는다."""
    evidence, actions = _graft_switches()
    response = make_response(render_template("cs/cs_agent_wam.html", app_id=env_text(APP_ID_ENV),
                                              graft_evidence=evidence, graft_actions=actions, assets=_ASSETS))
    response.headers["Cache-Control"] = "no-store"
    return response


#: 이 화면 아래에서 내주는 파일(상대 주소 이름 → static 안 자리).
_ASSETS = {"app.js": "js/cs-agent/wam-draft.js", "app-handoff.js": "js/cs-agent/wam-handoff.js",
           "app-graft.js": "js/cs-agent/wam-graft.js", "app.css": "css/contexts/cs/cs-wam.css"}


def cs_draft_wam_asset(name: str):
    """작은 창 꾸밈 · 스크립트 — 채널톡이 거쳐 여는 주소에서도 풀리게 화면 아래에서 내준다(정해진 파일만)."""
    response = send_from_directory(current_app.static_folder, _ASSETS[name], max_age=300)
    response.headers["Cache-Control"] = "public, max-age=300"
    return response


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "cs_draft_wam.cs_draft_wam": cs_draft_wam,
    "cs_draft_wam.cs_draft_wam_asset": cs_draft_wam_asset,
}
