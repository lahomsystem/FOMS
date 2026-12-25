"""AI 상담팀원 관리 패널 화면."""

from __future__ import annotations

from flask import render_template

from foms.areas.assistant.service.panel import panel_state
from foms.core.auth import login_required
from foms.core.db import get_db
from foms.services.datetime_kst import now_kst
from foms.web.auth import role_required

#: 차례 상태 · 감시 루프 결과 코드의 화면 이름(코드는 그대로 옆에 둔다).
STATE_LABELS = {"claimed": "일하는 중", "posting": "올리는 중", "posted": "메모 올림", "stored": "저장만",
                "skipped": "건너뜀", "failed": "실패", "superseded": "지난 초안", "staff_replied": "직원 답함"}

OUTCOME_LABELS = {"ok": "정상", "killed": "비상 정지로 쉼", "not_leader": "다른 컨테이너가 대표", "stopped": "멈춤 신호",
                  "pass_failed": "바퀴 실패"}


@login_required
@role_required(["ADMIN"])
def cs_agent_panel():
    """관리 패널(읽기 전용 렌더 — 쓰기는 JSON API).

    :return: ``admin/cs_agent.html`` 렌더 결과.
    """
    db = get_db()
    state = panel_state(db, now=now_kst())
    db.rollback()  # 읽기 트랜잭션을 닫는다(쓰기 없음)
    return render_template("admin/cs_agent.html", state=state, state_labels=STATE_LABELS,
                           outcome_labels=OUTCOME_LABELS)


#: endpoint 이름 → 새 view.
NEW_VIEWS = {
    "admin.cs_agent_panel": cs_agent_panel,
}
