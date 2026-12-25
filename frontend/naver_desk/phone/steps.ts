/** 겹을 닫지 않고 앞뒤 집으로 넘어간다. */
import { replacePaneState, withFindParam } from '../lib/address';
import { safeId, setText } from '../lib/dom';
import { markCurrent } from '../list/rows';
import { loadPane } from '../pane/load';
import { setPaneOfflist } from '../pane/offlist';
import { syncLayer } from './layer';

/** 몇 번째 집인지와 앞뒤 집을 막대에 적는다. */
export function syncLayerNav() {
    const rows = Array.prototype.slice.call(document.querySelectorAll('#wb-queue a.wb-row'))
        .filter(function (row: HTMLElement) { return !row.hidden; });
    const step = layerStep(rows, document.querySelector<HTMLElement>('#wb-queue a.wb-row[aria-current="true"]'));
    setText('wb-layer-pos', step.at === -1 ? '목록 밖' : (step.at + 1) + ' / ' + step.total);
    paintStep(document.getElementById('wb-layer-prev'), step.prev, '이전 주문');
    paintStep(document.getElementById('wb-layer-next'), step.next, '다음 주문');
}

/** 보이는 줄에서 지금 줄의 자리와 앞뒤 줄. 목록에 없는 집이면 자리는 -1 이다. */
function layerStep(rows: HTMLElement[], current: HTMLElement | null) {
    const at = current ? rows.indexOf(current) : -1;
    return {
        at: at,
        total: rows.length,
        prev: at > 0 ? rows[at - 1] : null,
        next: at !== -1 && at < rows.length - 1 ? rows[at + 1] : null
    };
}

/** 앞뒤로 가는 단추. 갈 집이 없으면 잠그고, 있으면 그 집 이름까지 읽히게 한다. */
function paintStep(btn: HTMLElement | null, row: HTMLElement | null | undefined, label: string) {
    if (!btn) {
        return;
    }
    const name = row && row.querySelector ? row.querySelector<HTMLElement>('.wb-row__name') : null;
    btn.setAttribute('aria-disabled', row ? 'false' : 'true');
    btn.setAttribute('aria-label', row ? label + ': ' + (name ? (name.textContent as string).trim() : '') : label + ' 없음');
    btn.setAttribute('data-link-id', row ? safeId(row.getAttribute('data-link-id')) : '');
}

/** 앞이나 뒤의 집을 연다. 뒤로가기가 목록으로 가도록 기록은 쌓지 않고 바꾼다. */
export function stepLayer(btn: HTMLButtonElement) {
    if (btn.getAttribute('aria-disabled') === 'true') {
        return;
    }
    const id = safeId(btn.getAttribute('data-link-id'));
    const row = id ? document.querySelector<HTMLAnchorElement>('#wb-queue a.wb-row[data-link-id="' + id + '"]') : null;
    if (!row) {
        syncLayer();
        return;
    }
    markCurrent(row);
    syncLayerNav(); // 이어서 눌러도 한 집씩 가게 답이 오기 전에 자리를 옮긴다
    setPaneOfflist(false);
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
