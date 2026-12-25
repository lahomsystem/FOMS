"""시공 처리 취소가 쓰는 이름과 단추 글, 취소할 수 없을 때의 오류."""

POLICY_CONSTRUCTION_UNDO = "STATE_CONSTRUCTION_UNDO"
EVENT_CONSTRUCTION_UNDONE = "CONSTRUCTION_UNDONE"
START, VISIT, COMPLETE, FAIL, AS_REGISTER, AS_AGAIN = "start", "visit", "complete", "fail", "as", "as_again"

#: 처리마다 취소 단추에 쓰는 글.
LABELS = {
    START: "시공 시작 취소",
    VISIT: "오늘 시공 끝 취소",
    COMPLETE: "시공 완료 취소",
    FAIL: "시공 불가 취소",
    AS_REGISTER: "AS 접수 취소",
    AS_AGAIN: "추가AS 취소",
}
AS_ACTIONS = (AS_REGISTER, AS_AGAIN)

#: 주문마다 남겨 두는 취소 기록 수.
KEEP = 5

#: 시공 시작을 취소할 때 이미 올린 사진이 있으면 켜는 칸. 다음에 시공을 시작할 때 사진을 비우지 않는다.
KEEP_EVIDENCE = "keep_evidence"

#: 시공 불가를 넘겨받은 팀이 일을 시작했다고 보는 이벤트의 앞글자.
RECEIVER_EVENTS = ("DRAWING_", "PRODUCTION_", "MEASUREMENT_", "PACKING_", "QUEST_")

#: 취소하면 앞 값으로 되돌리는 칸.
PATHS = (
    ("construction", "evidence"),
    ("schedule", "construction", "date"),
    ("schedule", "construction", "rescheduled"),
    ("schedule", "construction", "reschedule_reason"),
    ("workflow", "rework_reason"),
)
VISIT_STAGES = ("PRODUCTION", "CONSTRUCTION")


class UndoError(ValueError):
    """취소할 수 없는 까닭. 글이 화면에 그대로 보인다."""

    def __init__(self, code: str, message: str, status_code: int = 409):
        super().__init__(message)
        self.code = code
        self.status_code = status_code
