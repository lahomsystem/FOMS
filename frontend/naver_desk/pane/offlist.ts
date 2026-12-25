/** 목록에 없는 집을 열었을 때의 표시. */

/**
 * "지금 왼쪽 목록에 없는 집" 판정을 조각 교체 너머로 옮긴다.
 *
 * 판정 주체는 여전히 서버다(전체 렌더의 `_selected_offlist`). 다만 pane 프래그먼트
 * 응답에는 목록이 없어 서버가 같은 판정을 할 수 없고, 그 자리에서 술어를 다시
 * 구현하면 모집단 판정이 두 벌이 된다(v3 리뷰 H1 이 그 갈라짐에서 나왔다).
 * 그래서 값을 **여기서 들고 다닌다** — 행을 눌러 연 집은 정의상 목록 안이라 false 로
 * 내려가고, 발주확인 성공·뒤로가기처럼 **같은 집을 다시 받는** 경로는 직전 값을 유지한다.
 * 이게 없으면 발주확인을 누른 순간 경고만 사라지고 불가역 버튼은 그대로 남는다.
 */
let paneOfflist = false;

/** 지금 연 집이 왼쪽 목록에 없는지 적어 둔다. 조각을 갈아 끼운 뒤 `applyOfflistFlag` 가 이 값을 쓴다. */
export function setPaneOfflist(offlist: boolean): void {
    paneOfflist = offlist;
}

export function readOfflistFlag() {
    const note = document.getElementById('wb-offlist');
    return !!(note && !note.hasAttribute('hidden'));
}

export function applyOfflistFlag() {
    const note = document.getElementById('wb-offlist');
    if (!note) {
        return;
    }
    if (paneOfflist) {
        note.removeAttribute('hidden');
    } else {
        note.setAttribute('hidden', 'hidden');
    }
}
