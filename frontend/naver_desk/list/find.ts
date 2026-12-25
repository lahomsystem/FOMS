/** 목록에서 찾는다. 새로 그려도 찾던 말을 지킨다. */
import { syncBulk } from './picks';
import { syncLayerNav } from '../phone/steps';

/** 주소에 찾기 낱말(`q`)이 있으면 처리 탭 찾기 칸에 되심고 목록을 좁힌다(N-11 · 새로고침 뒤). */
export function restoreFindFromUrl() {
    const el = document.getElementById('wb-find');
    if (!el || isHistoryTab() || el.value) {
        return;
    }
    let word = '';
    try {
        word = String(new URL(window.location.href).searchParams.get('q') || '').trim();
    } catch (error) {
        word = '';
    }
    if (word) {
        el.value = word;
        applyFind(word);
        syncLayerNav();
    }
}

/** 지금 열린 탭이 이력인가 — 찾기 주체가 갈리는 유일한 분기다. */
export function isHistoryTab() {
    const root = document.querySelector('.naver-workbench');
    return !!root && root.dataset.activeTab === 'all';
}

/**
 * 찾기 낱말로 행을 숨기고 결과 수를 고지한다.
 *
 * 모집단은 처리 탭의 집 줄이다. 셀렉터에 이력 표 행이 남아 있는 이유는 서버 렌더가
 * 실패해 이력 탭에 옛 마크업이 오더라도 같은 규칙으로 동작하게 두기 위해서다 —
 * 정상 경로에서는 :func:`onInput` 이 이력 탭을 먼저 걸러 여기까지 오지 않는다.
 * @param {string} raw 사용자가 친 문자열.
 */
export function applyFind(raw) {
    const needle = String(raw || '').trim().toLowerCase();
    const rows = Array.prototype.slice.call(
        document.querySelectorAll('#wb-queue a.wb-row, table.wb-hist tbody tr[data-find]'));
    let shown = 0;
    rows.forEach(function (row) {
        const hay = row.getAttribute('data-find') || '';
        const hit = !needle || hay.indexOf(needle) !== -1;
        // hidden 은 CSS 없이도 먹는다 — 이 화면 CSS 가 늦게 와도 목록이 안 어긋난다.
        row.hidden = !hit;
        // 체크박스는 줄 링크 밖 형제다(N-36) — 줄 상자째 숨겨야 체크 칸만 떠 있지 않는다.
        const box = row.parentNode;
        if (box && box.classList && box.classList.contains('wb-rowbox')) {
            box.hidden = !hit;
        }
        if (hit) {
            shown += 1;
        }
    });
    const note = document.getElementById('wb-find-note');
    if (note) {
        // 조용히 좁히면 "집이 사라졌다"가 된다. 찾는 중일 때만 말한다.
        note.textContent = needle ? (shown + '주문 / ' + rows.length + '주문') : '';
    }
    // 숨은 줄이 선택에 남아 있으면 벌크가 화면에 없는 집으로 나간다(계약 §0-5).
    clearHiddenPicks();
    syncBulk();
}

/** 찾기로 숨겨진 행의 체크를 푼다 — 벌크 대상은 **화면에 보이는 집**의 부분집합이다. */
function clearHiddenPicks() {
    const boxes = document.querySelectorAll('#wb-queue .wb-rowbox[hidden] input.wb-pick:checked');
    Array.prototype.forEach.call(boxes, function (box) {
        box.checked = false;
    });
}

/**
 * 찾기 칸의 상태를 뜬다 — 화면 루트를 통째로 갈기 **직전**에 부른다.
 *
 * 전체 렌더는 이 칸을 늘 빈 채로 준다(서버는 사용자가 무엇을 쳤는지 모른다). 뜨지
 * 않고 갈면 조작 한 번에 낱말이 날아가, 큐에서 보던 자리를 다시 쳐서 찾아야 한다.
 * @returns {{value: string, focused: boolean, start: number, end: number}}
 */
export function captureFind() {
    const el = document.getElementById('wb-find');
    if (!el) {
        return { value: '', focused: false, start: 0, end: 0 };
    }
    const caret = el.value.length;
    let start = caret;
    let end = caret;
    try {
        // 캐럿 API 는 input 종류에 따라 던진다(email·number 계열). 지금 이 칸은
        // type="search" 라 안전하지만, 종류가 바뀌어도 낱말은 지키도록 감싸 둔다.
        start = el.selectionStart === null ? caret : el.selectionStart;
        end = el.selectionEnd === null ? caret : el.selectionEnd;
    } catch (error) {
        /* 캐럿만 잃는다 — 값과 포커스는 그대로 돌려준다. */
    }
    return { value: el.value, focused: document.activeElement === el, start: start, end: end };
}

/**
 * 뜬 찾기 상태를 새 칸에 옮겨 심고 목록을 **다시 좁힌다**.
 *
 * 값만 옮기고 좁히지 않으면 칸에는 낱말이 남았는데 전체 목록이 보인다 — 한 화면이
 * 두 말을 한다. 서버가 새로 준 목록(집 하나가 빠졌을 수 있다)에 같은 낱말을 먹인다.
 * @param {{value: string, focused: boolean, start: number, end: number}} state
 */
export function restoreFind(state) {
    const el = document.getElementById('wb-find');
    if (!el || !state) {
        return;
    }
    if (state.value) {
        el.value = state.value;
        applyFind(state.value);
    }
    if (state.focused) {
        // 치는 도중에 갱신이 끼어들면 포커스까지 잃는다 — 다음 글자가 허공으로 간다.
        el.focus();
        try {
            el.setSelectionRange(state.start, state.end);
        } catch (error) {
            /* 캐럿만 못 놓는다 — 커서는 글자 끝에 선다. */
        }
    }
}
