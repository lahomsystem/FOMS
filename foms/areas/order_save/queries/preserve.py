"""저장할 때 화면이 보내지 않은 값과 서버가 맡은 값을 지킨다 — DB 를 읽고 쓰는 곳."""

import copy


def pin_form_stage_to_server(old_sd: dict, structured_data: dict) -> None:
    """폼이 보낸 ``workflow.stage`` 를 서버의 지금 단계로 되돌린다.

    주문서 저장은 폼 내용만 저장하고 단계는 바꾸지 않는다. 서버에 단계가 있으면 그 값으로 덮어써서, 폼의
    단계 칸이나 오래 열어 둔 화면이 단계를 바꾸지 못하게 한다. 단계는 '단계 바꾸기' 주소로만 바꾼다.

    Args:
        old_sd: 저장하기 바로 전 서버의 주문 문서(단계는 이것을 믿는다).
        structured_data: 폼이 보낸 문서. ``workflow.stage`` 를 이 자리에서 고친다.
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
    # stage_override 표식과 보류(hold)도 서버 소유다. 폼은 workflow 를 페이지 로드 스냅샷에서 통째로
    # 복사해 보내므로, 그대로 받으면 오래된 탭이 방금 건 표식이나 보류를 되돌린다.
    for key in ("stage_override", "hold"):
        kept = old_wf.get(key)
        if isinstance(kept, dict):
            wf[key] = copy.deepcopy(kept)
        else:
            wf.pop(key, None)
