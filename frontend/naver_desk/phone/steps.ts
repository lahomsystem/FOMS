/** 겹을 닫지 않고 앞뒤 집으로 넘어간다. */
import { replacePaneState, withFindParam } from '../lib/address';
import { safeId, setText } from '../lib/dom';
import { markCurrent } from '../list/rows';
import { loadPane } from '../pane/load';
import { setPaneOfflist } from '../pane/offlist';
import { syncLayer } from './layer';

export function syncLayerNav() {
    const rows = Array.prototype.slice.call(document.querySelectorAll<HTMLElement>('#wb-queue a.wb-row'))
        .filter(function (row) { return !row.hidden; });
    const step = layerStep(rows, document.querySelector<HTMLElement>('#wb-queue a.wb-row[aria-current="true"]'));
    setText('wb-layer-pos', step.at === -1 ? '목록 밖' : (step.at + 1) + ' / ' + step.total);
    paintStep(document.getElementById('wb-layer-prev'), step.prev, '이전 주문');
    paintStep(document.getElementById('wb-layer-next'), step.next, '다음 주문');
}

/**
 * 지금 줄의 자리와 앞뒤 줄 — **지금 화면 목록 순서**(서버 정렬·칩 그대로, 찾기로 숨긴 줄은 뺀 목록).
 * 목록 밖 집(이력에서 연 집)은 자리가 없다(at -1, 앞뒤 없음). 순수 함수 — Node 로 돌려 본다.
 *
 * @param {Array} rows 보이는 줄(화면 순서).
 * @param {?Object} current 지금 줄.
 * @returns {{at: number, total: number, prev: ?Object, next: ?Object}}
 */
function layerStep(rows, current: HTMLElement) {
    const at = current ? rows.indexOf(current) : -1;
    return {
        at: at,
        total: rows.length,
        prev: at > 0 ? rows[at - 1] : null,
        next: at !== -1 && at < rows.length - 1 ? rows[at + 1] : null
    };
}

/** 이전/다음 버튼 — 끝이면 aria-disabled(초점은 받는다). 이름은 옆 사람까지 읽힌다. */
function paintStep(btn: HTMLButtonElement, row: HTMLElement, label: string) {
    if (!btn) {
        return;
    }
    const name = row && row.querySelector ? row.querySelector<HTMLElement>('.wb-row__name') : null;
    btn.setAttribute('aria-disabled', row ? 'false' : 'true');
    btn.setAttribute('aria-label', row ? label + ': ' + (name ? name.textContent.trim() : '') : label + ' 없음');
    btn.setAttribute('data-link-id', row ? safeId(row.getAttribute('data-link-id')) : '');
}

/** 이전/다음 — 옆 줄을 행 열기와 같은 길(markCurrent → loadPane)로 연다. 기록은 바꾼다(쌓지 않는다). */
export function stepLayer(btn: HTMLButtonElement) {
    if (btn.getAttribute('aria-disabled') === 'true') {
        return;
    }
    const id = safeId(btn.getAttribute('data-link-id'));
    const row = id ? document.querySelector<HTMLElement>('#wb-queue a.wb-row[data-link-id="' + id + '"]') : null;
    if (!row) {
        syncLayer();
        return;
    }
    markCurrent(row);
    syncLayerNav();        // 연달아 눌러도 한 칸씩 — 자리는 응답 전에 먼저 옮긴다
    setPaneOfflist(false);   // 왼쪽 목록의 줄을 연 것이다.
    const href = withFindParam(row.href);
    loadPane(id, href).then(function (ok) {
        if (ok) {
            replacePaneState(id, href, true);
            const layer = document.getElementById('wb-layer');
            if (layer) {
                layer.scrollTop = 0;
            }
            syncLayer();
        }
    });
}
