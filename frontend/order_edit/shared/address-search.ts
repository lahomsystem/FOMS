/** 주소 찾기 창에서 고른 주소를 주문서에 넣는다. */
import { html, setHtml } from '../../shell/html';
import { htmlAsWritten } from './html-as-written';

interface Address {
    road_address_name?: string;
    address_name?: string;
    building_name?: string;
    region_3depth_name?: string;
}

interface AddressAnswer {
    success?: boolean;
    message?: string;
    results?: Address[] | null;
}

const input = (id: string) => document.querySelector<HTMLInputElement>(`#${id}`);

function show(box: HTMLElement | null, text: string): void {
    if (box) box.textContent = text;
}

/** 찾은 주소 한 줄. 누르면 그 주소를 고른다. */
function addressRow(found: Address, list: HTMLElement, pick: (address: string) => void): HTMLButtonElement {
    const row = document.createElement('button');
    row.type = 'button';
    row.className = 'list-group-item list-group-item-action';
    const base = found.road_address_name || found.address_name || '-';
    const main = found.building_name ? `${base}, ${found.building_name}` : base;
    const sub = [found.building_name, found.region_3depth_name].filter(Boolean).join(' · ');
    setHtml(row, html`<div class="fw-semibold">${main}</div>${sub ? htmlAsWritten`<div class="small text-muted">
${sub}</div>` : ''}`);
    row.addEventListener('click', () => {
        pick(main);
        list.querySelectorAll('.list-group-item').forEach((one) => one.classList.remove('active'));
        row.classList.add('active');
    });
    return row;
}

/** 주소를 찾아 창에 늘어놓는다. 고른 주소는 `picked()` 로 읽는다. */
function addressFinder() {
    const status = document.getElementById('erp-address-modal-status');
    const list = document.getElementById('erp-address-modal-results');
    let picked = '';
    const clear = (text: string): void => {
        picked = '';
        show(status, text);
        if (list) list.innerHTML = '';
    };
    const pick = (address: string): void => { picked = address; };

    async function doAddressSearch(query: string): Promise<void> {
        if (!query.trim()) return;
        clear('검색 중...');
        try {
            const words = new URLSearchParams({ q: query.trim(), size: '10' });
            const res = await fetch(`/api/address/search?${words.toString()}`);
            const data = await res.json() as AddressAnswer;
            if (!data.success) {
                show(status, data.message || '검색 실패');
                return;
            }
            const results = data.results || [];
            show(status, `${results.length}건 검색됨. 주소를 선택한 뒤 상세주소 입력 후 '입력' 버튼을 누르세요.`);
            // 주소 찾기 창에는 결과 자리가 늘 있다.
            results.forEach((found) => list!.appendChild(addressRow(found, list!, pick)));
        } catch (e) {
            show(status, `검색 실패: ${String((e as Error | null)?.message || e)}`);
        }
    }

    return { find: doAddressSearch, clear, pick, picked: () => picked };
}

/** 고른 주소와 상세주소는 '입력'을 눌러야 주문서에 들어간다. */
export function bindAddressSearch(): void {
    const modalEl = document.getElementById('erpAddressSearchModal');
    // 창을 띄우는 bootstrap 은 모든 화면이 먼저 싣는다.
    const modal = modalEl ? new window.bootstrap!.Modal!(modalEl) : null;
    const address = input('erp-address');
    const query = input('erp-address-modal-query');
    const finder = addressFinder();

    document.getElementById('erp-address-modal-apply-btn')?.addEventListener('click', () => {
        const detail = (input('erp-address-modal-detail')?.value || '').trim();
        if (address) address.value = [finder.picked(), detail].filter(Boolean).join(' ');
        modal?.hide();
    });

    if (modal) {
        document.getElementById('erp-address-search-btn')?.addEventListener('click', () => {
            finder.clear('');
            if (query) query.value = address?.value || '';
            const detail = input('erp-address-modal-detail');
            if (detail) detail.value = '';
            modal.show();
            setTimeout(() => query?.focus(), 200); // 창이 뜨는 동안에는 칸에 커서가 들어가지 않는다.
        });
    }

    modalEl?.addEventListener('hidden.bs.modal', () => finder.pick(''));
    document.getElementById('erp-address-modal-search-btn')?.addEventListener('click', () => finder.find(query?.value || ''));
    query?.addEventListener('keydown', (e) => {
        if (e.key !== 'Enter') return;
        e.preventDefault();
        finder.find(query.value);
    });
}
