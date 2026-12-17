"""영어 표 — 도면별 자재 입력(설계서 ``docs/specs/2026-12-17-production-materials_SPEC.md`` §4 · §5, 시안 탭 ① · ②).

여기 두는 것: 카드 자재 칸 글(materials_macros.html) · 입력 창 틀 글(materials_modal.html), 스크립트(foms-production-materials*.js)가
쓰는 배지 · 안내 · 물음 글. 자재 이름 · 모델 번호 · 합계 줄의 자재 이름은 사람이 적은 글이라 옮기지 않는다(§2-2).
'닫기' · '저장' · 연결 끊김 · 저장 실패 글은 다른 표에 이미 있어 다시 적지 않는다. 뼈대 낱말(common.py CORE)을 지킨다 — 도면 = Drawing.
"""

from __future__ import annotations

_CELL: dict[str, object] = {
    "다 넣음": "All in",
    "도면 {k}/{n} 넣음": "Drawing {k}/{n} in",
    "미입력 · 도면 0/{n}": "Not entered · Drawing 0/{n}",
}

WORDS: dict[str, object] = {
    "자재": "Materials", **_CELL,
    "자재 입력": "Enter materials",
    "자재 목록": "Material list",
    "{n}공장": "Factory {n}",
    "판재를 몇 장 썼나요?": "How many boards did you use?",
    "앞 도면과 같게": "Same as previous drawing",
    "이 도면은 자재 없음": "No materials for this drawing",
    "+ 자재 추가": "+ Add material",
    "어떤 자재를 더 넣을까요?": "Which material do you want to add?",
    "본사 자재 목록에서 고르기 — 단위는 저절로 맞춰져요": "Pick from the office list — the unit is set for you",
    "목록에 없으면 직접 적기": "Not in the list? Type it",
    "예: 무늬목 시트, LED 바": "e.g. Veneer sheet, LED bar",
    "단위": "Unit",
    "자재 목록에도 넣기 — 다음부터 누구나 눌러 고를 수 있어요": "Also add to the material list — anyone can pick it next time",
    "그만두기": "Stop",
    "이 자재 넣기": "Add this material",
}

#: 자재 입력 창 스크립트.
SCRIPT: dict[str, object] = {
    **_CELL,
    "빼기": "Remove", "더하기": "Add",
    "{n}공장": "Factory {n}",
    "추가한 자재": "Added material",
    "+ 같은 자재 다른 번호": "+ Same material, other number",
    "모델 번호": "Model number",
    "모델 번호 — 본사 목록에 없음": "Model number — not in the office list",
    "+ 다른 번호": "+ Other number",
    "모델 번호를 적어 주세요 (이번 도면에만 쓰여요)": "Type the model number (used for this drawing only)",
    "같은 자재 · 다른 번호": "Same material · other number",
    "직접 적음": "Typed by hand",
    "모델 번호 (없으면 비워 두세요)": "Model number (leave blank if none)",
    "예: LX 오크 OK-09": "e.g. LX Oak OK-09",
    "도면 {no}": "Drawing {no}",
    "도면 바뀜 — 다시 확인": "Drawing changed — check again",
    "이 도면은 자재 없음으로 표시했어요": "Marked: no materials for this drawing",
    "자재 다시 넣기": "Enter materials again",
    "자재 없음": "No materials",
    "넣음 · 판재 {pc}장 + {ec}종": "In · {pc} boards + {ec} kinds",
    "넣음 · 판재 {pc}장": "In · {pc} boards",
    "아직 안 넣음": "Not entered yet",
    "이 주문 합계": "Order total",
    "이 주문 합계 — 아직 없음": "Order total — nothing yet",
    "본사 목록의 자재를 이미 다 넣었어요": "All materials in the office list are already added",
    "{name} 를 자재 목록에도 넣었어요": "{name} was also added to the material list",
    '{name} 줄을 넣었어요 · 본사에 "직접 적은 자재"로 알려져요': 'Added {name} · the office sees it as "typed by hand"',
    "{name} 줄을 넣었어요": "Added {name}",
    "자재를 고르거나 이름을 적어 주세요": "Pick a material or type a name",
    "도면 {n}장 — 한 장씩 넣어 주세요": ("{n} drawing — fill in one at a time", "{n} drawings — fill in one at a time"),
    "확정 도면이 아직 없어요": "No confirmed drawing yet",
    "저장하지 않은 자재가 있어요. 저장하지 않고 넘어갈까요?": "Some materials are not saved. Move on without saving?",
    '저장했어요. 아직 안 넣은 도면이 {left}장 남아서 목록에 "도면 {k}/{n} 넣음"으로 보여요':
        'Saved. {left} drawing(s) still not entered, so the list shows "Drawing {k}/{n} in"',
    "저장했어요. 목록의 자재 칸이 민트색으로 바뀌어요": "Saved. The materials box in the list turns mint",
    "첫 도면이라 가져올 앞 도면이 없어요": "This is the first drawing, so there is no previous drawing to copy",
    "앞 도면과 똑같이 넣었어요. 다른 곳만 고치세요": "Copied from the previous drawing. Fix only what is different",
    '이 도면은 자재 없음으로 셀게요. 목록에서는 "넣음"으로 쳐요': 'This drawing counts as no materials. The list counts it as "in"',
}
