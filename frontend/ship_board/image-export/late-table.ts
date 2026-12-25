/** 휴대폰에는 표가 없으니 그림을 만들 때 표만 따로 받아 끼운다. */

import { setHtml } from '../../shell/html';
import { serverPart } from '../lib/server-part';

const TABLE_LOADED = 'foms:ship-pc-table-loaded';

/** 자리표마다 받는 중인 표. 두 번 눌러도 한 번만 받는다. */
const loading = new WeakMap<Element, Promise<Element | null>>();

async function putTable(slot: Element, src: string): Promise<Element | null> {
    const r = await fetch(src, {
        credentials: 'same-origin',
        headers: { 'X-FOMS-ERP-SHELL': '1', Accept: 'text/html' }
    });
    if (!r.ok) throw new Error('표를 불러오지 못했습니다 (HTTP ' + r.status + ')');
    const drawn = await serverPart(r);
    if (!slot.isConnected) return null; // 그사이 화면이 바뀌었다
    const tpl = document.createElement('template');
    setHtml(tpl, drawn);
    const wrap = tpl.content.querySelector('.shipment-table-wrapper');
    const table = wrap?.querySelector('#shipment-dashboard-table');
    if (!wrap || !table) throw new Error('표를 불러오지 못했습니다 (응답에 표가 없다)');
    slot.replaceWith(wrap);
    document.dispatchEvent(new CustomEvent(TABLE_LOADED));
    return table;
}

/**
 * 서버는 휴대폰에 PC 표 대신 [data-ship-pc-table-deferred] 자리표만 그린다. 그 주소로 같은 화면을 받아 표만 끼운다.
 * 끼운 뒤 'foms:ship-pc-table-loaded' 를 알리면 줄 차례 · 시공자 색 · 칸 너비를 맡은 조각이 처음부터 있던 표처럼 맞춘다.
 */
export function loadDeferredPcTable(): Promise<Element | null> {
    const slot = document.querySelector('[data-ship-pc-table-deferred]');
    const src = slot?.getAttribute('data-ship-pc-table-src');
    if (!slot || !src) return Promise.resolve(null);
    const already = loading.get(slot);
    if (already) return already;
    const asked = putTable(slot, src);
    loading.set(slot, asked);
    asked.catch(() => { loading.delete(slot); });
    return asked;
}
