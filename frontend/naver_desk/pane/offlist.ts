/** 목록에 없는 집을 열었을 때의 표시. */

/**
 * 연 집이 왼쪽 목록에 없는지. 서버는 화면을 통째로 그릴 때만 알려 주므로 옆 창만 바꾸는 동안에는 여기서 들고 있는다.
 * 목록의 줄을 눌러 연 집이면 거짓이고, 같은 집을 다시 받을 때는 앞의 값을 그대로 쓴다.
 * 화면을 처음 열 때는 거짓이다. 서버가 그린 표시를 여기 담아 두면 뒤로가기로 연 다른 집에도 그 표시가 붙는다.
 */
let paneOfflist = false;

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
