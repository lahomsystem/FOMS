/** 목록에서 찾는다. 새로 그려도 찾던 말을 지킨다. */
import { syncBulk } from './picks';
import { syncLayerNav } from '../phone/steps';

/** 새로고침한 뒤 주소에 남은 찾는 말을 칸에 다시 넣고 목록을 좁힌다. */
export function restoreFindFromUrl() {
    const el = document.getElementById('wb-find') as HTMLInputElement | null;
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

/** 이력 탭인지. 처리 탭은 화면이 찾고 이력 탭은 서버가 찾는다. */
export function isHistoryTab() {
    const root = document.querySelector<HTMLElement>('.naver-workbench');
    return !!root && root.dataset.activeTab === 'all';
}

/** 찾는 말이 없는 줄을 숨기고 몇 건이 남았는지 적는다. */
export function applyFind(raw: string) {
    const needle = String(raw || '').trim().toLowerCase();
    const rows = Array.prototype.slice.call(
        document.querySelectorAll('#wb-queue a.wb-row, table.wb-hist tbody tr[data-find]'));
    let shown = 0;
    rows.forEach(function (row: HTMLElement) {
        const hay = row.getAttribute('data-find') || '';
        const hit = !needle || hay.indexOf(needle) !== -1;
        row.hidden = !hit;
        // 고르는 칸은 줄 밖에 있으니 상자째 숨긴다.
        const box = row.parentNode as HTMLElement | null;
        if (box && box.classList && box.classList.contains('wb-rowbox')) {
            box.hidden = !hit;
        }
        if (hit) {
            shown += 1;
        }
    });
    const note = document.getElementById('wb-find-note');
    if (note) {
        // 찾는 중이라고 알려 주지 않으면 집이 사라진 줄 안다.
        note.textContent = needle ? (shown + '주문 / ' + rows.length + '주문') : '';
    }
    clearHiddenPicks();
    syncBulk();
}

/** 숨은 줄의 고름을 푼다. 한꺼번에 보내기는 화면에 보이는 집에만 나가야 한다. */
function clearHiddenPicks() {
    const boxes = document.querySelectorAll('#wb-queue .wb-rowbox[hidden] input.wb-pick:checked');
    Array.prototype.forEach.call(boxes, function (box: HTMLInputElement) {
        box.checked = false;
    });
}

/** 화면을 다시 그리기 바로 전에 찾는 칸의 글과 커서를 적어 둔다. 서버가 주는 칸은 늘 비어 있다. */
export interface FindState {
    value: string;
    focused: boolean;
    start: number;
    end: number;
}

export function captureFind(): FindState {
    const el = document.getElementById('wb-find') as HTMLInputElement | null;
    if (!el) {
        return { value: '', focused: false, start: 0, end: 0 };
    }
    const caret = el.value.length;
    let start = caret;
    let end = caret;
    try {
        start = el.selectionStart === null ? caret : el.selectionStart;
        end = el.selectionEnd === null ? caret : el.selectionEnd;
    } catch (error) {
        /* 커서 자리만 모른다. 칸의 종류에 따라 물을 수 없다. */
    }
    return { value: el.value, focused: document.activeElement === el, start: start, end: end };
}

/** 새로 그린 칸에 찾던 말을 다시 넣고 새 목록도 같은 말로 좁힌다. */
export function restoreFind(state: FindState) {
    const el = document.getElementById('wb-find') as HTMLInputElement | null;
    if (!el || !state) {
        return;
    }
    if (state.value) {
        el.value = state.value;
        applyFind(state.value);
    }
    if (state.focused) {
        // 치는 도중에 화면이 바뀌어도 이어서 칠 수 있게 한다.
        el.focus();
        try {
            el.setSelectionRange(state.start, state.end);
        } catch (error) {
            /* 커서만 못 옮겼다. 글자 끝에 선다. */
        }
    }
}
