"""이름 있는 액션 유형(설계서 7.7 · 사장님 D104) — 화면 단추마다 하나. **선언만 있는 작은 목록**이다.

액션마다 이름 · 화면 이름 · 매개변수 꼴 · 제출 조건(권한 · 대상 · 기준 판) · 실패 말 · 끝난 말을 적는다. 엔진은 그대로
:func:`.apply.apply_change` 하나이고, 액션은 그 위 얇은 층이다(:mod:`.action_runner` 가 이름 → 서비스를 잇는다).

- **API 는 이 목록으로 본문을 검사한다**(:func:`parse` — 정한 칸 밖 · 꼴이 틀린 값은 400, 서비스에 닿기 전).
- **화면은 이 목록으로 단추 · 고르기 칸을 그린다**(:func:`specs` 를 ``data-actions`` 로 싣는다 — 이름 · 거절 칩 · 고칠 칸).
- **⑤-5 챗봇 · 에이전트 도구 목록**도 같은 목록에서 나온다(:func:`tool_specs` — JSON Schema 꼴 입력). **지금 에이전트 도구로
  내놓는 것은 읽기 셋뿐**이다(:data:`foms.services.brain.chat_tools.AGENT_TOOLS`) — 쓰기 액션은 하나도 모델 도구로 열지 않는다
  (:data:`AGENT_EXPOSED_WRITES` 빈 묶음). 챗봇 화면은 사람에게 ``propose_edit`` 를 권한다.
- 코드(에이전트) 길 액션은 :data:`AGENT_ACTION_TYPES` — 챗봇 '틀림' 신고 묶음(``report_conflict``)이 이 꼴로 선언되고
  :func:`foms.services.brain.action_runner.perform_agent` 로만 돈다(화면 단추 · HTTP 길 없음).
- 제안 · 결정 줄의 ``action`` · ``decided_action`` 칸(마이그레이션 ``brain_01``)이 여기 이름을 쓴다. 사람이 누르는 단추가
  아닌 이름(옮기기 ``import`` · 기간 끝남 ``expire`` · 다른 화면의 주간 고침 안 승인 ``weekly_fix``)은 :data:`SYSTEM_ACTIONS`,
  에이전트 길(새 항목 · 링크 제안)은
  :data:`AGENT_ACTIONS`.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping, Optional

from foms.services.brain.constants import (
    ANSWER_CODES, BULK_MAX, HUMAN_EDIT_FIELDS, KEY_RE, LAYERS, MAX_REASON, MAX_TEXT, REJECT_CODES,
)
from foms.services.brain.constants import LINK_CLOSE_ACTION, LINK_KEEP_ACTION, LINK_KINDS, LINK_RECHECK_ANSWERS
from foms.services.brain.display import LAYER_LABELS, REJECT_LABELS
from foms.services.brain.errors import BrainShapeError

#: 매개변수 꼴 — ``body`` 는 지식 글 길이까지의 글(③ 답의 사장님 글), ``flag`` 는 참 · 거짓, ``line`` 은 사람이 적은 한 줄
#: (거절 까닭 · '둘 다' 조건 — 빈 글도 받고 2 ~ 80자 · 관문은 서비스가 본다, :func:`.reject_notes.clean_line`).
KINDS: tuple[str, ...] = ("key", "int", "int_or_null", "text", "choice", "fields", "confirm", "ids", "id_list", "ms", "body",
                          "flag", "line")
_LINE_MAX = 200


@dataclass(frozen=True)
class Param:
    """매개변수 하나 — 이름 · 꼴(:data:`KINDS`) · 화면 이름 · 꼭 있어야 함 · 고른 값."""

    name: str
    kind: str
    label: str
    required: bool = True
    choices: tuple[str, ...] = ()


@dataclass(frozen=True)
class ActionType:
    """액션 유형 하나."""

    name: str
    label: str
    summary: str
    stage: str  # propose · decide
    endpoint: str
    params: tuple[Param, ...]
    criteria: tuple[str, ...]
    failures: tuple[str, ...]
    done: str
    ui: bool = True
    phone: bool = False
    admin_only: bool = False


#: 실패 코드 → 화면 말(서비스 오류 ``code`` 와 같은 이름 — 오류 글은 이 말만 나간다).
FAILURES: dict[str, str] = {
    "BRAIN_FORBIDDEN": "찾을 수 없습니다.",
    "BRAIN_BASE_CHANGED": "제안이 만들어진 뒤 지식 내용이 바뀌었습니다. 화면을 새로고침한 뒤 다시 확인해 주세요.",
    "BRAIN_CONFIRM": "승인하려면 바뀌는 값을 확인하고 확인란에 체크해 주세요.",
    "BRAIN_REJECTED_BEFORE": "같은 내용의 제안이 이미 거절되었습니다. 다시 등록할 수 없습니다.",
    "BRAIN_OPEN_PROPOSAL": "이 지식에 승인 대기 중인 제안이 있습니다. 승인 대기에서 그 제안을 먼저 처리해 주세요.",
    "BRAIN_ROLLBACK_BLOCKED": "이후 반영에서 같은 지식이 다시 수정되어 이 반영 전체를 되돌릴 수 없습니다. 지식마다 하나씩 되돌려 주세요.",
    "BRAIN_GROUP": "묶음이 바뀌었습니다. 화면을 새로고침한 뒤 다시 확인해 주세요.",
    "BRAIN_SHAPE": "입력한 값이 올바르지 않습니다. 입력란을 확인해 주세요.",
    "BRAIN_RETIRED": "이 지식은 지금 쓰지 않아서 고칠 수 없습니다.",
    "BRAIN_TARGET": "지금 상태에서는 처리할 수 없습니다. 이미 처리되었거나 바뀐 내용이 없습니다. 화면을 새로고침해 주세요.",
    "BRAIN_GATE": "내용 검사를 통과하지 못했습니다. 개인정보, 한자, 출처 없는 숫자가 들어 있는지 확인해 주세요.",
    "BRAIN_LINK_LIMIT": "이 종류의 연결은 더 추가할 수 없습니다(연결 개수 한도 초과). 기존 연결을 먼저 해제해 주세요.",
    "BRAIN_EXTERNAL_MISSING": "연결할 견적 계산기 자료나 설정이 없거나 지금 확인할 수 없습니다. 연결 대상을 확인해 주세요.",
    "BRAIN_LINK_RULE": "연결 규칙에 맞지 않아 연결할 수 없습니다. 근거 종류와 맞지 않는 대상인지, '필요'와 '제외'가 함께 걸려 있는지, 연결이 서로 꼬리를 무는지 확인해 주세요.",
    "BRAIN_DOC_SYNC": "AI 상담이 참고하는 지식 문서가 회사 지식과 달라서 반영하지 않았습니다. 관리자에게 두 내용을 맞춰 달라고 요청해 주세요.",
    # 연결 수명(설계 글 2026-11-29 3.4 · 단계 5) — 그대로 둘 수 없는 연결 · 사람이 이은 연결이 닿은 지식 지우기
    "BRAIN_LINK_KEEP": "지금 연결 규칙에 맞지 않아 이 연결은 유지할 수 없습니다. 연결을 해제해 주세요.",
    "BRAIN_HUMAN_LINK": "사람이 승인한 연결이 걸려 있어 삭제할 수 없습니다. 이 지식의 상세 화면에서 사용 중지를 제안해 주세요.",
    "BRAIN_ERROR": "처리하지 못했습니다. 화면을 새로고침한 뒤 다시 시도해 주세요.",
}
#: 사람이 누르는 단추가 아닌 이름 — 옮기기 · 기간 끝남(밤 단계) · 주간 고침 안 승인(그 화면 단추 — :mod:`.template_fix`) ·
#: 배운 것 바로 반영(:data:`.apply.AUTO_ACTION`)과 그것을 사장님이 살펴본 결과(봤음 · 지움 — :mod:`.learned`) · 합치기 카드의
#: 자식 제안(만든 이름 은퇴 · 연결, 닫은 이름 ``merge``)과 되돌린 카드(:mod:`.merge_apply`).
SYSTEM_ACTIONS: tuple[str, ...] = ("import", "expire", "weekly_fix", "auto_learn", "auto_learn_seen", "auto_learn_undone",
                                   "merge", "merge_retire", "merge_link", "merge_undone",
                                   "bundle", "bundle_link", "bundle_undone",  # 묶음 · 결정 기록 카드 자식(:mod:`.bundle_apply`)
                                   "born_link", "born",  # 딸린 연결 제안 · 닫은 이름(:mod:`.born_apply`)
                                   LINK_KEEP_ACTION, LINK_CLOSE_ACTION,  # 연결 다시 보기(:mod:`.link_life_act`)가 만든 · 닫은 이름
                                   "link_pick_other", "recheck_keep")  # ⑥ 카드 고르기 결정 동작(:mod:`.link_pick`)
#: 에이전트 · 코드 길의 제안 이름(새 항목 · 링크 · 챗봇 틀림 신고 묶음 · 다시 배운 사진 교훈 카드 · 합치기 카드 · 11-13 연결 다시
#: 보기 카드 — 화면 단추 없음).
AGENT_ACTIONS: tuple[str, ...] = ("propose_create", "propose_link", "report_conflict", "photo_relearn", "propose_merge",
                                  "link_recheck", "propose_group", "propose_decision")  # 묶음 · 결정 기록 카드(cq-ruler 3단계)
#: 에이전트(모델)에게 도구로 내놓은 쓰기 액션 — 지금은 없다(읽기만 — 설계서 5절 · 10.1 '챗봇은 쓰지 않는다').
AGENT_EXPOSED_WRITES: tuple[str, ...] = ()

_KEY = Param("key", "key", "지식 코드")
_BASE = Param("base_version", "int", "기준 버전")
_REASON = Param("reason", "text", "사유")
_CHANGE = Param("change_id", "int", "제안 번호")
_MS = Param("view_ms", "ms", "결정까지 걸린 밀리초", required=False)
_CONFIRM = Param("confirm", "confirm", "중요한 값 확인", required=False)
_SEE = "볼 수 있는 항목(보기 범위)"
_DECIDE = ("결정 권한(층 승인자 · 사장님 몫 — D101)", _SEE, "열린 제안")
_PROPOSE_FAIL = ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_BASE_CHANGED", "BRAIN_REJECTED_BEFORE", "BRAIN_TARGET",
                 "BRAIN_RETIRED")  # 은퇴 항목은 글 고침 · 연결 더하기를 받지 않는다
_DECIDE_FAIL = ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_TARGET", "BRAIN_BASE_CHANGED", "BRAIN_CONFIRM",
                "BRAIN_LINK_LIMIT", "BRAIN_EXTERNAL_MISSING",  # 링크 더하기 — 연결 개수 상한 · 바깥 정본 실재(D105)
                "BRAIN_DOC_SYNC")  # 지식 문서 유형 — 상담 지식 문서를 같이 다시 쓴다(7.5)
_PROPOSALS = "brain_review_api.brain_propose"

ACTIONS: dict[str, ActionType] = {a.name: a for a in (
    ActionType("propose_edit", "수정 제안", "수정할 내용을 승인 대기에 등록합니다. 승인되면 반영됩니다.", "propose",
               _PROPOSALS, (_KEY, _BASE, Param("after", "fields", "수정 내용"), _REASON,
                            Param("direct", "flag", "바로 반영", required=False),
                            Param("ack", "flag", "경고를 보고 그대로 저장", required=False)),
               (_SEE, "기준 판 = 지금 판", "같은 제안이 거절된 적 없음", "속성 틀(7.7)"), _PROPOSE_FAIL,
               "승인 대기에 등록했습니다."),
    ActionType("propose_retire", "사용 중지 제안", "승인되면 AI가 이 지식을 더 이상 쓰지 않습니다.", "propose",
               _PROPOSALS, (_KEY, _BASE, _REASON), (_SEE, "기준 판 = 지금 판", "아직 은퇴 안 함"), _PROPOSE_FAIL,
               "승인 대기에 등록했습니다."),
    ActionType("propose_delete", "삭제 제안", "승인되면 이 지식을 삭제합니다. 변경 이력은 남습니다.", "propose",
               _PROPOSALS, (_KEY, _BASE, _REASON), (_SEE, "기준 판 = 지금 판"), _PROPOSE_FAIL, "승인 대기에 등록했습니다."),
    ActionType("item_rollback", "이 버전으로 되돌리기 제안", "예전 버전의 내용으로 되돌리자는 제안을 승인 대기에 등록합니다. 바로 바뀌지 않습니다.",
               "propose", _PROPOSALS, (_KEY, Param("to_version", "int", "되돌릴 버전"), _REASON), (_SEE, "그 판을 볼 수 있음"),
               _PROPOSE_FAIL, "승인 대기에 등록했습니다."),
    ActionType("apply", "승인", "제안 내용을 그대로 반영합니다. 새 버전이 만들어집니다.", "decide", "brain_review_api.brain_apply",
               (_CHANGE, Param("base_version", "int_or_null", "기준 버전"), _CONFIRM, _MS),
               (*_DECIDE, "기준 판 = 지금 판", "등급 B 는 핵심 값 확인"), _DECIDE_FAIL, "승인했습니다. 지금부터 이 내용이 적용됩니다.",
               phone=True),
    ActionType("edit_apply", "수정 후 승인", "승인하는 사람이 바뀔 값을 수정한 뒤 반영합니다. 처음 제안된 값도 기록에 남습니다.", "decide",
               "brain_review_api.brain_apply",
               (_CHANGE, Param("base_version", "int_or_null", "기준 버전"), Param("edits", "fields", "수정한 값"), _CONFIRM,
                _MS), (*_DECIDE, "기준 판 = 지금 판", "고친 값이 속성 틀에 맞음"), _DECIDE_FAIL,
               "수정한 내용으로 승인했습니다."),
    ActionType("reject", "거절", "거절 사유를 고르고, 필요하면 한 줄을 더 적어 거절합니다. 같은 제안이 다시 올라오지 않도록 기록에 남깁니다.",
               "decide", "brain_review_api.brain_reject",
               (_CHANGE, Param("code", "choice", "거절 사유", choices=REJECT_CODES),
                Param("note", "line", "거절 사유 한 줄", required=False), _MS), _DECIDE,
               ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_TARGET", "BRAIN_GATE"), "거절했습니다. 같은 제안은 다시 올라오지 않습니다."),
    # [모르겠음] — 카드를 닫지 않고 맨 뒤로 미룬다(설계 글 2026-12-08 D363 — :mod:`.unsure`). 새 질문 카드 단추만 쓴다(ui=False).
    ActionType("unsure", "모르겠음", "카드를 닫지 않고 맨 뒤로 미뤄 둡니다. 창을 닫아도 '모르겠다고 한 것'으로 남습니다.", "decide",
               "brain_review_api.brain_unsure", (_CHANGE, _MS), _DECIDE, ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_TARGET"),
               "맨 뒤로 미뤄 두었습니다.", ui=False),
    # 묶음 결정 — 같은 물음의 카드 묶음을 한 번에 승인하고 틀린 줄만 거절한다(설계 글 2026-12-08 일 3 — :mod:`.group_decide`). ui=False.
    ActionType("group_decide", "묶음 결정", "같은 물음으로 묶인 카드를 한 번에 맞다고 승인하고, 틀리다고 표시한 줄만 거절합니다. 줄마다 따로 저장해 "
               "한 줄이 막혀도 나머지는 그대로 갑니다.", "decide", "brain_review_api.brain_group",
               (Param("ids", "ids", "묶음의 제안 번호들"), Param("wrong", "id_list", "틀리다고 표시한 제안 번호들", required=False),
                Param("seen_ms", "ms", "묶음을 보는 데 걸린 밀리초", required=False)),
               (*_DECIDE, "보낸 카드가 서버가 다시 센 묶음 한 개 안에 있음"),
               ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_GROUP"), "처리했습니다.", ui=False),
    # 묶음 승인 되돌리기 — 묶음 결정으로 넣은 연결을 도로 빼고 그 제안을 다시 연다(:mod:`.group_undo`). 결과 알림줄 단추만 쓴다(ui=False).
    ActionType("group_undo", "묶음 승인 되돌리기", "묶음으로 한꺼번에 승인한 줄의 연결을 도로 빼고 그 제안을 승인 대기로 다시 올립니다. 거절한 줄은 "
               "그대로 두고, 한 줄이 막혀도 나머지는 되돌립니다.", "decide", "brain_review_api.brain_group_undo",
               (Param("group", "text", "묶음 번호"),),
               ("묶음을 승인한 사람이나 사장님(ADMIN)", _SEE, "승인한 지 하루 안", "그 뒤에 연결이 또 바뀌지 않음"),
               ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_TARGET"), "되돌렸습니다. 승인 대기에서 다시 처리해 주세요.", ui=False),
    ActionType("reopen", "방금 처리한 항목 되돌리기",
               "방금 내가 거절한 제안을 다시 엽니다. 질문 답으로 반영한 지식 수정은 이전 내용으로 되돌리고, 연결 대상을 고르며 추가한 "
               "연결은 해제합니다.", "decide", "brain_review_api.brain_reopen",
               (_CHANGE, Param("undo_edit", "int", "함께 반영한 지식 수정 번호", required=False),
                Param("undo_link", "int", "선택하며 함께 추가한 연결 제안 번호", required=False)),
               ("결정 권한(층 승인자 · 사장님 몫 — D101)", _SEE, "내가 하루 안에 거절한 제안", "같이 넣은 고침 뒤에 또 바뀌지 않음"),
               ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_TARGET", "BRAIN_DOC_SYNC"),
               "되돌렸습니다. 다시 처리해 주세요.", ui=False),
    # ③ 질문 카드 답 한 번에 저장(설계서 2026-11-26 온톨로지 잇기 3.2 — :mod:`.question_answer`). 그 카드 단추만 쓴다(ui=False).
    ActionType("answer_question", "질문 답 저장",
               "질문 카드의 답을 한 번에 저장합니다. 수정할 내용이 있으면 지식 수정 제안과 반영, 카드 닫기, 사장님이 적은 내용 기록을 "
               "함께 하고, 하나라도 막히면 모두 취소합니다.", "decide", "brain_review_api.brain_answer",
               (_CHANGE, Param("code", "choice", "답", choices=ANSWER_CODES),
                Param("text", "body", "사장님이 적은 내용", required=False),
                Param("base_version", "int_or_null", "해당 지식의 기준 버전"),
                Param("money_ok", "flag", "금액 알림을 보고 그대로 저장", required=False), _MS),
               ("사장님(ADMIN)만 — ③ 질문 카드", _SEE, "열린 질문 카드", "고칠 글이 있으면 기준 판 = 지금 판"),
               ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_TARGET", "BRAIN_BASE_CHANGED", "BRAIN_CONFIRM",
                "BRAIN_REJECTED_BEFORE", "BRAIN_DOC_SYNC"),
               "처리했습니다.", ui=False, admin_only=True),
    ActionType("bulk_apply", "한꺼번에 승인", "확인할 값이 없는 제안을 한꺼번에 승인합니다. 관리자는 다른 이름 등록과 같은 값이 적힌 문서 표시 제안도 함께 승인할 수 있습니다.",
               "decide", "brain_review_api.brain_bulk_apply", (Param("ids", "ids", "제안 번호들"), _MS),
               (*_DECIDE, "모두 등급 A 또는 (관리자 · 이름표만 · 사본 링크만)"), ("BRAIN_SHAPE",), "승인했습니다."),
    ActionType("recheck", "이상 없음", "내용은 그대로 두고 마지막 확인일만 오늘로 바꿔 바로 반영합니다. 다음 확인일도 그만큼 뒤로 미뤄집니다.",
               "decide", "brain_review_api.brain_recheck_confirm", (_KEY, Param("version", "int", "현재 버전"), _MS),
               ("결정 권한", _SEE, "지금 판 = 화면 판", "열린 제안 없음"),
               ("BRAIN_FORBIDDEN", "BRAIN_BASE_CHANGED", "BRAIN_OPEN_PROPOSAL", "BRAIN_DOC_SYNC"),
               "확인했습니다. 다음 확인일이 뒤로 미뤄졌습니다.", phone=True),
    # 연결 다시 보기(설계 글 2026-11-29 연결 수명 3.4 · 3.5 — :mod:`.link_life_act`). 다시 확인 칸의 연결 줄 단추 둘만 쓴다(ui=False
    # — 줄마다 한 번).
    ActionType("recheck_link", "연결 다시 확인", "연결한 뒤 내용이 바뀌었거나 사용이 끝난 지식의 연결을 유지하거나 해제합니다.",
               "decide", "brain_review_api.brain_recheck_link",
               (Param("kind", "choice", "연결 종류", choices=LINK_KINDS), Param("from", "key", "시작 지식 코드"),
                Param("to", "text", "연결 대상 코드"), Param("version", "int", "현재 연결 버전"),
                Param("answer", "choice", "연결 유지 또는 해제", choices=LINK_RECHECK_ANSWERS), _MS),
               ("사장님(ADMIN)만", _SEE, "다시 볼 연결(까닭 있음)", "지금 연결 판 = 화면 판", "그 연결에 열린 제안 없음",
                "그대로 두기는 지금 규칙(허용 짝 · 링크 제약 · 바깥 자리)을 지남 · 은퇴 줄은 닫기만"),
               ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_TARGET", "BRAIN_BASE_CHANGED", "BRAIN_OPEN_PROPOSAL",
                "BRAIN_LINK_KEEP"), "처리했습니다.", ui=False, phone=True, admin_only=True),
    ActionType("release_rollback", "이 반영 이전으로 되돌리기",
               "고른 반영에서 한 분야(공통 바탕, 상담, 도면, 생산)의 변경을 그 반영 이전 상태로 되돌립니다. 되돌린 기록도 변경 이력에 남습니다.", "decide",
               "brain_review_api.brain_release_rollback",
               (Param("number", "int", "반영 차수"), Param("layer", "choice", "분야", choices=LAYERS),
                Param("confirm_number", "int", "반영 차수 확인")),
               ("사장님(ADMIN)만", "판 0 아님", "뒤 판이 같은 항목을 안 고침"),
               ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_TARGET", "BRAIN_ROLLBACK_BLOCKED", "BRAIN_LINK_LIMIT",
                "BRAIN_EXTERNAL_MISSING", "BRAIN_DOC_SYNC"),  # 뺀 링크를 다시 더할 때 — 연결 개수 상한 · 바깥 정본 실재(D105)
               "반영 이전 상태로 되돌렸습니다. 되돌린 기록도 변경 이력에 남습니다.", admin_only=True),
    # AI 가 배운 것(사장님 11-19 — 승인 없이 바로 반영된 학습을 나중에 살펴본다, :mod:`.learned`). 그 화면만 쓴다(ui=False).
    ActionType("learned_seen", "이상 없음", "AI가 학습해 바로 반영한 지식을 확인했다고 기록합니다. 지식 내용은 바뀌지 않습니다.", "decide",
               "brain_review_api.brain_learned_seen", (_CHANGE,), ("사장님(ADMIN)만", "AI 가 바로 넣은 지식 · 아직 안 봄"),
               ("BRAIN_FORBIDDEN", "BRAIN_TARGET"), "확인했습니다.", ui=False, admin_only=True),
    ActionType("learned_fix", "수정", "AI가 학습해 바로 반영한 지식의 이름과 내용을 수정해 바로 반영합니다.", "decide",
               "brain_review_api.brain_learned_fix", (_CHANGE, Param("after", "fields", "수정한 값")),
               ("사장님(ADMIN)만", "AI 가 바로 넣은 지식", "그 지식이 지금 있음"),
               ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_TARGET", "BRAIN_OPEN_PROPOSAL", "BRAIN_DOC_SYNC"),
               "수정했습니다. 지금부터 이 내용이 적용됩니다.", ui=False, admin_only=True),
    ActionType("learned_undo", "삭제", "AI가 학습해 바로 반영한 지식을 삭제합니다. 수정한 것은 이전 내용으로, 연결한 것은 해제합니다.", "decide",
               "brain_review_api.brain_learned_undo", (_CHANGE,),
               ("사장님(ADMIN)만", "AI 가 바로 넣은 지식", "그 뒤에 또 바뀌지 않음", "사람이 이은 연결이 닿지 않음"),
               ("BRAIN_FORBIDDEN", "BRAIN_TARGET", "BRAIN_OPEN_PROPOSAL", "BRAIN_DOC_SYNC", "BRAIN_HUMAN_LINK"),
               "삭제했습니다. AI가 더 이상 이 지식을 쓰지 않습니다.", ui=False, admin_only=True),
    # ⑥ 규칙 잇기 · 다시 보기 카드 고르기(설계 글 2026-11-29 카드 다듬기 2단계 4 · 3단계 4 — :mod:`.link_pick`). 그 카드 단추만.
    ActionType("link_pick", "선택", "연결 카드에서 연결할 대상(이 지식, 다른 지식, 둘 다)을, 다시 확인 카드에서 연결 유지, 연결 대상 변경, "
               "연결 해제 가운데 하나를 골라 한 번에 저장합니다. 하나라도 막히면 모두 취소합니다.", "decide", "brain_review_api.brain_pick",
               (_CHANGE, Param("pick", "choice", "선택한 항목", choices=("this", "other", "both", "keep", "drop")),
                Param("to", "key", "선택한 연결 대상", required=False), Param("when", "line", "언제 어느 쪽인지 한 줄", required=False),
                Param("note", "line", "사유 한 줄", required=False), Param("base_version", "int_or_null", "기준 버전"), _MS),
               ("사장님(ADMIN)만 — ⑥ 규칙 잇기 · 다시 보기 카드", _SEE, "열린 카드", "고른 끝은 카드에 보인 고를 곳 안",
                "빼기는 까닭 한 줄"),
               ("BRAIN_FORBIDDEN", "BRAIN_SHAPE", "BRAIN_TARGET", "BRAIN_BASE_CHANGED", "BRAIN_GATE", "BRAIN_LINK_LIMIT",
                "BRAIN_LINK_RULE", "BRAIN_EXTERNAL_MISSING", "BRAIN_DOC_SYNC"), "처리했습니다.", ui=False, admin_only=True),
    # 합치기 카드 되돌리기(설계 글 2026-11-29 6절 — :mod:`.merge_apply`). '방금 정한 것' 줄 단추만 쓴다(ui=False).
    ActionType("merge_undo", "합치기 되돌리기", "승인한 합치기를 한 번에 원래대로 되돌립니다. 사용 중지한 지식, 옮긴 연결, 다른 이름이 모두 돌아옵니다.",
               "decide", "brain_review_api.brain_merge_undo", (_CHANGE,),
               ("사장님(ADMIN)만", "승인한 합치기 카드", "그 뒤에 또 바뀌지 않음"),
               ("BRAIN_FORBIDDEN", "BRAIN_TARGET", "BRAIN_LINK_LIMIT", "BRAIN_LINK_RULE", "BRAIN_EXTERNAL_MISSING",
                "BRAIN_DOC_SYNC"), "합치기를 되돌렸습니다. 사용 중지했던 지식과 연결이 원래대로 돌아왔습니다.", ui=False, admin_only=True),
    # 묶음 · 결정 기록 카드 되돌리기(설계 글 2026-11-29-brain-cq-ruler 3단계 5 — :mod:`.bundle_apply`). '방금 정한 것' 줄 단추만.
    ActionType("bundle_undo", "되돌리기", "승인한 옵션 분류 카드나 결정 기록 카드가 만든 항목을 삭제합니다. 그 항목에 연결된 것도 함께 해제됩니다.",
               "decide", "brain_review_api.brain_bundle_undo", (_CHANGE,),
               ("사장님(ADMIN)만", "승인한 묶음 · 결정 기록 카드", "그 뒤에 또 바뀌지 않음 · 다른 연결이 닿지 않음"),
               ("BRAIN_FORBIDDEN", "BRAIN_TARGET", "BRAIN_DOC_SYNC"), "되돌렸습니다. 새로 만든 항목과 그 연결을 삭제했습니다.",
               ui=False, admin_only=True),
)}


#: 코드(에이전트) 길 액션 — 같은 꼴(이름 · 매개변수 · 조건 · 실패 말)로 선언한다. 사람 단추 목록(:data:`ACTIONS`)과 따로다.
AGENT_ACTION_TYPES: dict[str, ActionType] = {a.name: a for a in (
    ActionType("report_conflict", "틀린 답 신고 취합",
               "물어보기에서 서로 다른 두 사람 이상이 같은 지식에 '틀린 답'을 누르면 승인 담당자에게 내용 확인 제안을 등록합니다.", "propose",
               "", (_KEY,),
               ("서로 다른 사람 2명 이상(지금 판에 대한 신고)", "그 신고로 연 엇갈림 제안이 없음", "관문 셋(7.7 · D105)"),
               ("BRAIN_TARGET", "BRAIN_GATE", "BRAIN_SHAPE"), "승인 대기에 등록했습니다.", ui=False),
)}


def known_names() -> frozenset[str]:
    """제안 · 결정 줄의 액션 칸에 들어갈 수 있는 이름 모두."""
    return frozenset(ACTIONS) | frozenset(SYSTEM_ACTIONS) | frozenset(AGENT_ACTIONS)


def get(name: Any) -> ActionType:
    """이름 → 액션(모르는 이름은 꼴 오류)."""
    action = ACTIONS.get(name) if isinstance(name, str) else None
    if action is None:
        raise BrainShapeError([f"action: {' / '.join(ACTIONS)} 가운데 하나여야 한다"])
    return action


def _int(value: Any) -> bool:
    """정수인가(참 · 거짓 빼고)."""
    return isinstance(value, int) and not isinstance(value, bool)


def _fields_ok(value: Any) -> bool:
    """고칠 칸 묶음 — 이름 · 글 · 유효 기간 또는 ``payload.<칸>``(종류별 틀은 서비스가 본다), 값은 글 · 수 · 목록 · 없음."""
    if not isinstance(value, dict) or not value or len(value) > 20:
        return False
    names_ok = all(isinstance(k, str) and (k in HUMAN_EDIT_FIELDS or (k.startswith("payload.") and 8 < len(k) <= 48))
                   for k in value)
    return names_ok and all(v is None or isinstance(v, (str, int, float, list)) for v in value.values())


def _ok(param: Param, value: Any) -> bool:
    """값 하나가 꼴에 맞나."""
    kind = param.kind
    checks = {
        "key": lambda v: isinstance(v, str) and bool(KEY_RE.fullmatch(v)),
        "int": _int,
        "int_or_null": lambda v: v is None or _int(v),
        "text": lambda v: isinstance(v, str) and bool(v.strip()) and len(v) <= MAX_REASON,
        "choice": lambda v: v in param.choices,
        "fields": _fields_ok,
        "confirm": lambda v: isinstance(v, dict) and isinstance(v.get("field"), str) and isinstance(v.get("value"), str),
        "ids": lambda v: isinstance(v, list) and 0 < len(v) <= BULK_MAX and all(_int(i) for i in v),
        "id_list": lambda v: isinstance(v, list) and len(v) <= BULK_MAX and all(_int(i) for i in v),
        "ms": lambda v: _int(v) and 0 <= v <= 86_400_000,
        "body": lambda v: isinstance(v, str) and bool(v.strip()) and len(v) <= MAX_TEXT,
        "flag": lambda v: isinstance(v, bool),
        "line": lambda v: isinstance(v, str) and len(v) <= _LINE_MAX,
    }
    return checks[kind](value)


def parse(name: Any, body: Mapping[str, Any], *, agent: bool = False) -> tuple[ActionType, dict[str, Any]]:
    """본문을 그 액션의 매개변수로 검사한다 — 정한 칸만 · 꼴이 맞아야(틀리면 :class:`BrainShapeError`, 칸 이름만 싣는다).
    ``agent`` 면 코드 길 액션 목록(:data:`AGENT_ACTION_TYPES`)에서 찾는다."""
    if agent:
        action = AGENT_ACTION_TYPES.get(name) if isinstance(name, str) else None
        if action is None:
            raise BrainShapeError([f"action: {' / '.join(AGENT_ACTION_TYPES)} 가운데 하나여야 한다"])
    else:
        action = get(name)
    problems, out = [], {}
    for param in action.params:
        present = param.name in body and body[param.name] is not None
        if not present:
            if param.required and param.kind != "int_or_null":
                problems.append(f"{param.name}: 꼭 있어야 한다")
            out[param.name] = None
            continue
        if not _ok(param, body[param.name]):
            problems.append(f"{param.name}: {param.label} 꼴이 맞지 않는다")
            continue
        out[param.name] = body[param.name]
    if problems:
        raise BrainShapeError(problems)
    return action, out


def message(code: str) -> str:
    """실패 코드 → 화면 말."""
    return FAILURES.get(code, FAILURES["BRAIN_ERROR"])


def _param_spec(param: Param) -> dict[str, Any]:
    """매개변수 → 화면 · 도구 표(거절 칩은 이름까지)."""
    spec: dict[str, Any] = {"name": param.name, "kind": param.kind, "label": param.label, "required": param.required}
    if param.choices:
        labels = {"code": REJECT_LABELS, "layer": LAYER_LABELS}.get(param.name, {})
        spec["choices"] = [{"value": c, "label": labels.get(c, c)} for c in param.choices]
    if param.kind == "fields":
        spec["fields"] = list(HUMAN_EDIT_FIELDS) + ["payload.<속성 틀 칸>"]
    return spec


def specs(*, ui_only: bool = True) -> list[dict[str, Any]]:
    """화면에 싣는 액션 표(``data-actions``) — 이름 · 화면 이름 · 단계 · 매개변수 · 조건 · 실패 말 · 휴대폰 · 사장님만."""
    return [{"name": a.name, "label": a.label, "summary": a.summary, "stage": a.stage,
             "params": [_param_spec(p) for p in a.params], "criteria": list(a.criteria),
             "failures": {code: FAILURES[code] for code in a.failures}, "done": a.done, "phone": a.phone,
             "admin_only": a.admin_only} for a in ACTIONS.values() if a.ui or not ui_only]


_JSON_TYPES = {"key": {"type": "string"}, "int": {"type": "integer"}, "int_or_null": {"type": ["integer", "null"]},
               "text": {"type": "string", "maxLength": MAX_REASON}, "fields": {"type": "object"},
               "confirm": {"type": "object", "properties": {"field": {"type": "string"}, "value": {"type": "string"}}},
               "ids": {"type": "array", "items": {"type": "integer"}, "maxItems": BULK_MAX},
               "id_list": {"type": "array", "items": {"type": "integer"}, "maxItems": BULK_MAX},
               "ms": {"type": "integer", "minimum": 0}, "body": {"type": "string", "maxLength": MAX_TEXT},
               "flag": {"type": "boolean"}, "line": {"type": "string", "maxLength": _LINE_MAX}}


def tool_specs(names: Optional[tuple[str, ...]] = None) -> list[dict[str, Any]]:
    """⑤-5 챗봇 · 에이전트 도구 목록 — 이름 · 설명(요약 + 제출 조건) · JSON Schema 입력."""
    tools = []
    for action in ACTIONS.values():
        if names is not None and action.name not in names:
            continue
        props = {p.name: ({"type": "string", "enum": list(p.choices)} if p.kind == "choice" else dict(_JSON_TYPES[p.kind]))
                 for p in action.params}
        tools.append({"name": "brain_" + action.name, "description": action.summary + " 조건: " + " · ".join(action.criteria),
                      "input_schema": {"type": "object", "properties": props, "additionalProperties": False,
                                       "required": [p.name for p in action.params if p.required]}})
    return tools
