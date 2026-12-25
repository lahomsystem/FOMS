"""저장할 때 화면이 보내지 않은 값과 서버가 맡은 값을 지킨다 — DB 를 읽고 쓰는 곳."""

import copy


def _pin_form_stage_to_server(old_sd: dict, structured_data: dict) -> None:
    """폼 payload 의 workflow.stage 를 서버 현재 단계로 고정한다(단계 불변).

    STATE-FORM-01: structured PUT 은 폼 데이터만 저장하고 단계 전이는 하지 않는다.
    old_sd 에 단계가 있으면 그 값으로 강제해, 폼 select(전진 포함)나 stale 탭이 상태를
    바꾸지 못하게 한다. 실제 단계 변경은 stage-override API(explicit override)만 담당한다.

    Args:
        old_sd: 저장 직전 서버 structured_data(단계 SSOT).
        structured_data: 클라이언트가 보낸 폼 payload(이 자리에서 stage 를 덮어씀).

    Returns:
        None. ``structured_data['workflow']['stage']`` 를 in-place 로 고정한다.
    """
    if not isinstance(old_sd, dict) or not isinstance(structured_data, dict):
        return
    old_wf = old_sd.get("workflow") if isinstance(old_sd.get("workflow"), dict) else {}
    old_stage = old_wf.get("stage")
    if not old_stage:
        return
    wf = structured_data.setdefault("workflow", {})
    if not isinstance(wf, dict):
        wf = {}
        structured_data["workflow"] = wf
    wf["stage"] = old_stage
    # stage_override 표식도 서버 소유다. 폼은 workflow 를 페이지 로드 스냅샷에서 통째로
    # 복사해 보내므로, 표식을 그대로 받으면 오래된 탭이 방금 건 override 표식을 되돌린다.
    old_marker = old_wf.get("stage_override")
    if isinstance(old_marker, dict):
        wf["stage_override"] = copy.deepcopy(old_marker)
    else:
        wf.pop("stage_override", None)
