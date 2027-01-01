"""패킹 창과 상차 완료 글의 영어 표."""

from __future__ import annotations

WORDS: dict[str, str | tuple[str, str]] = {
    # [패킹] 단추 · 창 머리 · 합계
    "패킹": "Packing", "패킹 {x}/{n}": "Packing {x}/{n}",  # 체크한 줄 / 전체(packing_entry)
    "패킹 체크 열기": "Open packing check", "출발 보고됨": "Departure reported",
    "출발 보고됨 · {at}": "Departure reported · {at}",  # 보고한 때와 사람 이름
    "출고 패킹": "Packing for shipping", "제품별 패킹 항목을 체크하세요.": "Check the packing items for each product.",
    "공장마다 패킹 항목을 체크하세요.": "Check the packing items for each factory.",
    # 창 아래 줄. '주문 #{no}' 만 열쇠로 두면 번호 자리가 뒤 글까지 삼키므로 문장째 둔다
    "주문 #{no} · 제품별 패킹 항목을 체크하세요.": "Order #{no} · Check the packing items for each product.",
    "주문 #{no} · 공장마다 패킹 항목을 체크하세요.": "Order #{no} · Check the packing items for each factory.",
    "전체 완료": "All done", "불러오는 중...": "Loading...", "불러오는 중": "Loading",
    "패킹 체크리스트": "Packing checklist", "{f}공장 패킹 체크리스트": "Factory {f} packing checklist", "공장": "Factory",
    # 줄 · 누락 신고 · 줄 더하기
    "누락 신고": "Report missing", "누락 사유 선택": "Pick why it is missing", "누락": "Missing",
    "미입고": "Not received", "수량 부족": "Too few",  # '파손'은 defects.py 에 있다
    "항목 추가 (예: 상판 유리)": "Add an item (e.g. glass top)", "추가 항목 이름": "New item name", "수량": "Quantity", "추가": "Add",
    "{f}공장 줄은 {f}공장에서 체크해요.": "Factory {f} rows are checked at Factory {f}.",
    "2공장 도면이 생기기 전에 체크한 {n}줄은 공장마다 다시 체크해 주세요.": (
        "Check again per factory the {n} row checked before Factory 2 drawings existed.",
        "Check again per factory the {n} rows checked before Factory 2 drawings existed."),
    # 상차 완료 → 출발 보고 단추
    "상차 완료 → 출발 보고": "Loading done → Report departure", "한 번 더 탭해 확정": "Tap again to confirm",
    "보고 중...": "Reporting...", "출발 보고 완료": "Departure report done", "처리 중...": "Saving...",
    "{f}공장 상차 완료": "Factory {f} loading done", "{f}공장 상차 완료 {at}": "Factory {f} loading done {at}",
    # 공장 표시가 끼어 글이 갈린 뒤의 뒤 글(foms-packing-factory-view.js facText)
    "상차 완료": "Loading done", "상차 완료 {at}": "Loading done {at}",
    "제작 완료 뒤에 상차 완료할 수 있어요.": "can mark loading done only after it is Complete.",
    # 오류 글(패킹 API · 권한 거절 · 스크립트)
    "요청에 실패했습니다.": "The request failed.", "로그인이 필요합니다.": "Please log in.",
    "출고 패킹 수정 권한이 없습니다.": "You cannot change the shipping packing.", "주문을 찾을 수 없습니다.": "Could not find the order.",
    "공장 값이 올바르지 않아요.": "The factory value is not valid.", "어느 공장 줄인지 골라 주세요.": "Pick which factory the row is for.",
    "updates·add·departed 중 하나가 필요합니다.": "One of updates, add or departed is needed.",
    "updates는 배열이어야 합니다.": "updates must be a list.", "add는 객체여야 합니다.": "add must be an object.",
    "허용되지 않은 issue 값입니다.": "This issue value is not allowed.", "추가 항목 label이 필요합니다.": "The new item needs a name.",
    "If-Match 형식이 올바르지 않습니다.": "The If-Match format is not valid.",
    "공장마다 상차하는 주문이 아니에요. 화면을 다시 열어 주세요.": "This order does not use loading per factory. Open the screen again.",
    "전 항목 체크 후 출발 보고": "Check every item, then report departure",
    "{f}공장 제작 완료 뒤에 상차 완료할 수 있어요.": "Factory {f} can mark loading done only after it is Complete.",
    "이 주문에는 {f}공장 줄이 없어요.": "This order has no Factory {f} rows.",
    "{f}공장 줄을 모두 체크해야 상차 완료할 수 있어요.": "Check every Factory {f} row before marking loading done.",
    "{f}공장 줄은 {f}공장에서 체크해요. 내 공장({g}공장) 줄만 체크할 수 있어요.":
        "Factory {f} rows are checked at Factory {f}. You can check only your factory (Factory {g}) rows.",
    "{f}공장 줄은 체크할 수 없어요.": "You cannot check Factory {f} rows.",
    "협력사 계정으로는 이 작업을 할 수 없습니다.": "Partner accounts cannot do this.",
    "조회 전용 계정은 이 작업을 할 수 없습니다.": "View-only accounts cannot do this.",
    "이 화면/작업 권한이 없습니다.": "You do not have access to this screen or task.", "관리자 전용 작업입니다.": "Only an admin can do this.",
    "권한이 없습니다.": "You do not have permission.", "이 작업 권한이 없는 팀입니다.": "Your team cannot do this.",
    "이 주문에 배정된 담당자만 가능합니다.": "Only the person assigned to this order can do this.",
    "패킹 내용을 저장하지 못했습니다. 잠시 뒤 다시 해 주세요.": "The packing was not saved. Try again in a moment.",
    # 주문을 고치는 공용 길의 거절 글(revision.py · transition_errors.py)
    "그사이 이 주문이 바뀌었습니다. 화면을 새로 고친 뒤 다시 해 주세요.": "This order changed in the meantime. Refresh the screen and try again.",
    "그사이 이 주문의 상태가 바뀌었습니다. 화면을 새로 고친 뒤 다시 해 주세요.":
        "The status of this order changed in the meantime. Refresh the screen and try again.",
    "지금 단계에서는 할 수 없습니다. 화면을 새로 고친 뒤 다시 해 주세요.": "This cannot be done at the current stage. Refresh the screen and try again.",
    "열어 둔 화면이 오래되어 저장하지 못했습니다. 화면을 새로 고친 뒤 다시 해 주세요.":
        "Your screen is out of date, so it was not saved. Refresh the screen and try again.",
    "앞서 누른 것은 이미 저장되었습니다. 화면을 새로 고쳐 확인한 뒤 다시 해 주세요.":
        "Your earlier tap was already saved. Refresh the screen, check it, then try again.",
    "처리하지 못했습니다. 잠시 뒤 다시 해 주세요.": "It could not be done. Try again in a moment.",
    "요청을 처리하는 중 오류가 발생했습니다. 잠시 후 다시 시도해 주세요.": "Something went wrong. Try again in a moment.",
    # 작업 시트의 주문 진행 창(erp_mobile_order_timeline_sheet)
    "주문 진행": "Order progress",
}
