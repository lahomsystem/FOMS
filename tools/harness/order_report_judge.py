"""판정 일꾼 보고를 적지 못했거나 버린 줄 세기(기간 보고 `order_report.py` 의 한 갈래, 설계서 959줄 ③).

훅이 `gate_log.jsonl` 에 남긴 `judge-skip` 까닭 글을 허용 목록과 맞춰 '규칙대로 버림'과 '적으려다 실패'로 가른다.
목록에 없는 글은 실패로 센다. 이름은 `order_report` 가 그대로 다시 내보낸다.
"""

from __future__ import annotations

import re
from typing import Any

JUDGE_DROPPED = ("judge-dropped", "judge-skip")  # 판정 일꾼 보고를 (일부라도) 카드에 적지 않은 줄(`judge.py`)
# `judge-skip` 줄의 까닭 글을 셋으로 가른다. 글 틀의 `{}` 자리는 아무 글이나 맞는다.
# 훅 글과 이 목록이 어긋나면(훅에 새 까닭이 생기거나 글이 바뀌면) `test_order_report_proofs.py` 의 대조 시험이 깨진다.
# ① 훅이 규칙대로 버린 글 — 숫자만 보인다.
JUDGE_DROP_OK = (
    "같은 일꾼의 두 번째 보고입니다",  # judge.py MSG_SECOND
    "판정 일꾼에게 덧말을 보낸 뒤의 보고입니다",  # judge.py MSG_SENT
    "일꾼이 아직 끝나지 않았습니다(상태: {})",  # judge.py take_report — 백그라운드 부름(끝날 때 Stop 이 적는다)
    "일꾼 종류가 mockup-judge 가 아닙니다({})",  # judge.py take_report — 판정 일꾼이 아님
    "일꾼 기록에 적힌 종류가 판정 일꾼(mockup-judge)이 아닙니다({})",  # judge.py take_report
    "지시문이 표지 한 줄이 아니었습니다. 판정 일꾼을 표지 한 줄로 다시 불러 주세요",  # MSG_UNTAGGED
    "판정하는 동안 총괄이 판정 없이 풀어 주는 줄('{}')을 새로 적었으니 판정 일꾼을 다시 불러 주세요",  # MSG_CLAIMED
    "판정하는 동안 파일이 고쳐졌으니 판정 일꾼을 다시 불러 주세요",  # judge.py MSG_CHANGED
    "카드 {} 가 이미 닫혔습니다",  # judge.py record
    "보고 끝에 judge-json 덩어리가 없습니다",  # judge_plan.py — 아래 여덟은 일꾼 보고 꼴이 규칙에 어긋남
    "judge-json 을 읽지 못했습니다",  # judge_plan.py json.loads 실패 — 장부가 아니라 보고 글이 깨짐
    "judge-json 모양이 맞지 않습니다",
    "judge-json 의 카드({})가 이 창의 카드가 아닙니다",
    "judge-json 의 {} 모양이 맞지 않습니다",
    "판정 줄의 {} 를 읽지 못했습니다",
    "result 는 pass · fail 둘뿐입니다({})",
    "이 판정 호출에 없던 항목의 판정입니다(#{})",
    "판정하는 동안 {}의 파일이 바뀌었습니다({}).{} {}다른 창에서 고쳤을 수도 있으니, "
    "그 창의 일이 끝난 뒤에 판정 일꾼을 다시 불러 주세요",  # judge_tree.py MSG_TREE_MAIN
    "판정하는 동안 {}의 파일이 바뀌었습니다({}).{} 판정 일꾼을 다시 불러 주세요",  # judge_tree.py MSG_TREE
    # judge_tree.py MSG_TREE_UNSURE — 지문 기준이 덜 떴거나 뜨다 실패해 확실치 않아 버림(12-20, `tree_wait.py`)
    "판정하는 동안 파일이 바뀌었는지 확인하지 못해({}) 판정이 확실치 않습니다. 카드에 적지 않았으니 판정 일꾼을 다시 불러 주세요",
    "보고 글이 비어 있었습니다. 백그라운드로 불러 보고가 오지 않았을 수 있으니, "
    "이번에는 끝날 때까지 기다리는 방식으로 표지 한 줄만 써서 다시 불러 주세요",  # judge_stop.py MSG_BLANK
    # judge.py · judge_stop.py MSG_LIGHT — 가벼운 카드 창은 `brief.py` 가 호출 줄을 적지 않는다. 두 길이 `judge.is_light`
    # 로 같이 가려, 앞에서 부르든 백그라운드로 부르든 이 글로 버린다. 부를 때 가벼웠다가 도는 사이 큰 일이
    # 된 카드는 아래 MSG_TURNED_BIG 이다.
    "이 창의 카드는 큰 일 카드가 아니라서 판정을 적지 않습니다. 판정은 큰 일 카드에만 적힙니다",
    # judge.py · judge_stop.py MSG_TURNED_BIG — 부를 때 가벼웠다가(`judge_light` 줄) 도는 사이 큰 일이 된 카드. 다시 부르면 적힌다.
    "판정 일꾼을 부를 때는 가벼운 카드였는데 일꾼이 도는 사이 큰 일 카드가 되었습니다. "
    "이 판정은 적지 않았으니 판정 일꾼을 표지 한 줄로 다시 불러 주세요",
    # judge.py · judge_stop.py MSG_CARD_CHANGED — 가벼운 카드에서 부른 뒤(`judge_light` 줄의 호출 번호는 맞음) 창의
    # 카드가 다른 카드로 바뀜. 그 판정은 지금 카드의 것이 아니니 버리고, 지금 카드에서 다시 부르면 적힌다.
    "판정 일꾼을 부른 뒤 창의 카드가 바뀌었습니다. "
    "이 판정은 적지 않았으니 지금 카드에서 판정 일꾼을 표지 한 줄로 다시 불러 주세요",
    "일꾼 종류가 mockup-judge 가 아닙니다(일꾼 기록 {} · 입력 {})",  # judge_stop.py _check
    "판정 보고에 합격 · 불합격을 매긴 항목이 하나도 없어 적을 것이 없었습니다",  # judge.py MSG_NOTHING
)
# 예전 훅이 규칙대로 버리며 적은 글(지금 훅은 쓰지 않는다 — 실제 gate_log 12-12 · 12-13 줄).
JUDGE_DROP_LEGACY = (
    "백그라운드로 불러 보고 글이 오지 않았습니다(async_launched)",
    "지시문이 표지 한 줄이 아니었습니다(tagged 가 거짓)",
)
# ② 훅이 적으려다 실패한 글 — 기준 0건. 목록에 없는 글(모르는 글)도 여기로 센다 — 모르면 깨끗하다고 하지 않는다.
JUDGE_WRITE_FAILED = (
    "창 장부를 읽거나 쓰지 못했습니다({}: {})",  # judge.py take_report — 창 장부 읽기 · 잠금 · 쓰기 실패
    "카드 장부를 읽거나 쓰지 못했습니다({}: {})",  # judge.py record — 카드 장부 읽기 · 잠금 · 쓰기 실패
    "카드 기록이 없습니다",  # judge.py record — 창의 카드인데 events.jsonl 이 없음
    "판정 일꾼을 부른 시각을 읽지 못했습니다",  # judge.py — 창 장부의 호출 줄이 깨짐
    "일꾼 번호를 읽지 못했습니다",  # judge.py — 보고 응답에 일꾼 번호가 없음
    "창 기록을 읽지 못해 이 보고가 어느 판정 호출의 것인지 맞추지 못했습니다({})",  # judge_stop.py MSG_NO_LEDGER
    "이 일꾼의 기록을 찾지 못했습니다. 아직 쓰이는 중이거나 깨졌을 수 있으니 판정 일꾼을 다시 불러 주세요",  # MSG_NO_PAIR
    # judge.py · judge_stop.py MSG_NO_CALL — 부를 때부터 큰 일 카드였던 창에서만 나온다(부를 때 가벼웠으면 두 길 모두 MSG_LIGHT · MSG_TURNED_BIG).
    # 큰 일 카드 창의 판정 일꾼 부름은 표지가 맞든 틀리든 `brief.py` 가 호출 줄을 적으므로, 호출 줄이 없다는 것은
    # 그 줄을 못 적었거나 짝을 못 맞춘 것이라 실패로 센다.
    "이 보고가 어느 판정 호출의 것인지 찾지 못했습니다. 판정 일꾼을 표지 한 줄로 부르지 않았거나 "
    "호출 기록이 맞지 않습니다. 표지 한 줄로 다시 불러 주세요",
)
# `hook_errors.jsonl` 의 판정 훅 고장 줄 가운데 판정을 막지 않은 고장 — 실패로 세지 않는다. 판정을 이미 적었거나
# 적을 것이 없던 뒤의 고장과, 작업 폴더 지문을 못 뜬 고장(지문을 못 떠도 판정은 그대로 적는다, `judge_tree.check_tree`)이다.
# 줄 머리로 가른다(고장 줄은 300자에서 잘리므로 고정된 글을 앞에 둔다).
JUDGE_ERR_AFTER_WRITE = (
    "뺀 항목 줄을 gate_log 에 못 적음(",  # judge.py — 판정은 카드에 적혔고 뺀 번호 알림 줄만 못 씀
    ".empty 표시를 지우지 못했습니다(",  # judge.py — 판정은 카드에 적혔고 0줄 표시만 못 지움
    "판정 줄이 없다는 기록을 남기지 못했습니다: ",  # judge_stop.py ERR_NOTHING — 적을 줄이 0개였음
    "다시 보고를 옮겨 적었다는 기록을 남기지 못했습니다: ",  # judge_stop.py ERR_RECORDED — 판정은 적혔음
    "메인 지문 까닭 줄을 gate_log 에 못 적음(",  # judge.py _note_tree — 판정은 적혔고 메인 지문 까닭 줄만 못 씀
    # tree_print.py `_log(device, …)` — 판정 훅이 넘긴 이름으로 남는 작업 폴더 지문 고장(판정을 막지 않는다)
    "부른 자리의 작업 폴더를 찾지 못함(",
    "부른 자리의 작업 폴더를 찾다 멈춤(",
    "roots.json 을 읽지 못함(",
    "카드 장부의 고친 뿌리를 읽지 못함(",
    "메인 뿌리를 찾지 못함: ",
    "지문 시간 상한 ",
    "지문을 뜨지 못함(",
    "지문을 뜨다 멈춤: ",
    "지문 칸을 만들다 멈춤: ",
    "메인 겹침을 따지지 못함(",
    "지문을 견주지 못함: ",
    # tree_wait.py — 기준을 떨어진 프로세스로 뜨는 길(12-20). 견주지 못한 고장은 판정을 '확실치 않음'으로 버리고
    # (위 MSG_TREE_UNSURE 버림 줄로 센다) 고장 줄은 까닭을 남길 뿐이다. 띄우지 못하면 그 자리에서 떠 판정을 지킨다.
    "지문 뜨는 프로세스를 띄우지 못해 이 자리에서 뜸",
    "판정 지문 기준이 아직 없음(덜 뜸 · 못 띄움): ",
    "판정 지문을 견주지 못함(",
    "판정 지문을 견주다 멈춤: ",
)


def _template_re(templates: tuple[str, ...]) -> re.Pattern[str]:
    """글 틀 묶음을 한 정규식으로 — `{}` 자리는 아무 글이나 맞는다."""
    return re.compile("|".join(re.escape(t).replace(re.escape("{}"), ".*") for t in templates), re.S)


_DROP_OK_RE = _template_re(JUDGE_DROP_OK + JUDGE_DROP_LEGACY)
_WRITE_FAILED_RE = _template_re(JUDGE_WRITE_FAILED)
JUDGE_DEVICES = ("judge", "judge_stop")  # 판정 훅의 고장 줄(`hook_errors.jsonl` 의 device) — 버림 줄조차 못 쓴 경우


def row_reasons(row: dict[str, Any]) -> list[str]:
    raw = row.get("reasons") or []
    return [raw] if isinstance(raw, str) else [str(x) for x in raw]


def judge_counts(gate: list[dict[str, Any]], errors: list[dict[str, Any]]) -> dict[str, int]:
    """판정 보고를 적으려다 실패한 수(`judge_failed`, 기준 0건)와 훅이 설계대로 버린 수(`judge_dropped`, 숫자만).

    `judge-skip` 줄은 까닭 글이 규칙대로 버린 글(`JUDGE_DROP_OK` · `JUDGE_DROP_LEGACY`)에 맞을 때만 버림으로
    세고, 적으려다 실패한 글(`JUDGE_WRITE_FAILED`)이나 목록에 없는 글은 실패로 센다. `judge-dropped` 줄(호출에 없던
    번호만 빼고 나머지는 적음)은 버림이다. `hook_errors.jsonl` 의 판정 훅 고장 줄도 실패로 세되, 판정을 막지
    않은 고장(이미 적었거나 적을 것이 없던 뒤 · 지문 고장, `JUDGE_ERR_AFTER_WRITE`)은 뺀다(고장 줄은 '훅 고장'에도 함께 잡힌다)."""
    failed = dropped = 0
    for r in gate:
        if r.get("rule") not in JUDGE_DROPPED:
            continue
        why = " ".join(row_reasons(r))
        if r.get("rule") == "judge-dropped" or (not _WRITE_FAILED_RE.fullmatch(why) and _DROP_OK_RE.fullmatch(why)):
            dropped += 1
        else:
            failed += 1
    failed += sum(1 for r in errors if r.get("device") in JUDGE_DEVICES
                  and not str(r.get("err") or "").startswith(JUDGE_ERR_AFTER_WRITE))
    return {"judge_failed": failed, "judge_dropped": dropped}
