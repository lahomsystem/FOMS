/** 출고 표의 칸 하나에서 그림에 옮겨 적을 글을 읽는다. 고치던 칸은 저장 전 값을 읽는다. */

// 그림에 담지 않는 것: 누르는 단추 · 칸 너비 손잡이 · 아이콘 · 빈칸 안내와, 화면에만 두는 안내 글([data-ship-img-skip] —
// 별도 시공의 '품목 표시 필요' · '설정에 없는 이름'). 그림의 시공자 칸에는 이름 · 종류 글 · 상차 표만 남는다.
const SKIP_SELECTOR = 'button, .col-resize-handle, .address-row-actions, .line-remove-btn,'
    + ' .site-extra-placeholder, i, svg, datalist, [data-ship-img-skip]';
// view(span) + edit(input) 가 짝으로 들어있는 행. 편집 중 미저장 값을 반영하려고
// input 이 있으면 input.value 를 믿는다(템플릿이 저장값으로 초기화하므로 안전).
const VALUE_ROW_SELECTOR = '.shipment-text-row, .shipment-site-extra-row';

/** 공백 정리 후 비어있지 않을 때만 라인으로 push. */
function pushLine(out: string[], text: string | null) {
    const t = (text ?? '').replace(/\s+/g, ' ').trim();
    if (t) out.push(t);
}

/** 줄바꿈을 살려야 하는 글(AS 내용 · 자재)을 줄마다 넣는다. */
function pushMultiline(out: string[], text: string | null) {
    (text ?? '').split(/\r?\n/).forEach((part) => {
        const t = part.replace(/[ \t]+/g, ' ').trim();
        if (t) out.push(t);
    });
}

/** 글을 통째로 읽는 칸(입력 칸 · 고르는 칸 · 보기와 고치기가 짝인 줄)이면 그 글, 속을 더 들여다볼 것이면 null. */
function wholeText(node: Element): string | null {
    if (node instanceof HTMLInputElement || node instanceof HTMLTextAreaElement) return node.value;
    if (node instanceof HTMLSelectElement) return node.options[node.selectedIndex]?.textContent ?? '';
    if (!node.matches(VALUE_ROW_SELECTOR)) return null;
    const input = node.querySelector<HTMLInputElement | HTMLTextAreaElement>('input, textarea');
    if (input) return input.value;
    return (node.querySelector('.shipment-text-view, .site-extra-view') ?? node).textContent;
}

/** 보이는 글을 줄마다 모은다. 누르는 단추 같은 것은 빼고, 입력 칸은 적힌 값을 읽는다. */
function collectLines(node: Node, out: string[]): void {
    if (node.nodeType === Node.TEXT_NODE) {
        pushLine(out, node.nodeValue);
        return;
    }
    if (!(node instanceof Element) || node.matches(SKIP_SELECTOR)) return;
    const whole = wholeText(node);
    if (whole !== null) {
        pushLine(out, whole);
        return;
    }
    node.childNodes.forEach((child) => { collectLines(child, out); });
}

/** td 의 표시 텍스트 라인 배열. */
export function cellLines(td: Element | null): string[] {
    const out: string[] = [];
    if (td) collectLines(td, out);
    return out;
}

export interface Customer {
    name: string;
    phone: string;
    /** 전체 검색 결과에만 있다. 줄마다 날짜가 달라 그림에도 싣는다. */
    days?: string;
}

/** 고객 셀: 이름(뱃지 제거) + 전화. */
export function customerValue(td: Element | null): Customer {
    const result: Customer = { name: '', phone: '' };
    if (!td) return result;
    const nameDiv = td.querySelector('div');
    if (nameDiv) {
        const clone = nameDiv.cloneNode(true) as Element;
        // 자가실측 · 잔금 완료 등 화면 전용 뱃지는 이미지에서 제외.
        clone.querySelectorAll('.badge, .ship-paid').forEach((badge) => { badge.remove(); });
        result.name = (clone.textContent || '').replace(/\s+/g, ' ').trim();
    }
    const phoneNode = td.querySelector('small');
    if (phoneNode) result.phone = (phoneNode.textContent || '').replace(/\s+/g, ' ').trim();
    const days = td.querySelector('[data-ship-search-day]');
    if (days) result.days = cellLines(days).join(' · ');
    return result;
}

/** 제품 셀 라인. AS 행은 자재(있으면) 또는 AS 내용 박스 텍스트. */
export function productLines(td: Element | null, isAs: boolean): string[] {
    const out: string[] = [];
    if (!td) return out;
    if (isAs) {
        const material = td.querySelector('.shipment-as-material-line');
        if (material) {
            out.push('[자재]');
            pushMultiline(out, material.textContent);
            return out;
        }
        const box = td.querySelector('.bg-light-danger') || td;
        pushMultiline(out, box.textContent);
        return out;
    }
    td.querySelectorAll('.shipment-product-line').forEach((line) => {
        pushLine(out, line.textContent);
    });
    return out;
}

/** 규격 셀 라인. AS 행은 'AS'. */
export function specLines(td: Element | null, isAs: boolean): string[] {
    if (isAs) return ['AS'];
    const out: string[] = [];
    if (!td) return out;
    td.querySelectorAll('.shipment-spec-line').forEach((line) => {
        pushLine(out, line.textContent);
    });
    return out;
}

/**
 * 상차 셀: 제품 줄마다 상차 공장 목록(1 · 2, 두 곳이면 둘 다). 글을 긁지 않고 칩의 data-load-place /
 * 고르기 단추의 눌림(aria-pressed + data-load-val)에서 읽는다. AS 행 · 값 없는 줄은 빈 목록.
 */
export function loadPlaces(td: Element | null, isAs: boolean): number[][] {
    const out: number[][] = [];
    if (!td || isAs) return out;
    td.querySelectorAll('.shipment-load-line').forEach((line) => {
        const places: number[] = [];
        line.querySelectorAll('[data-load-chip]').forEach((chip) => {
            places.push(parseInt(chip.getAttribute('data-load-place') ?? '', 10));
        });
        line.querySelectorAll('[data-load-pick][aria-pressed="true"]').forEach((btn) => {
            places.push(parseInt(btn.getAttribute('data-load-val') ?? '', 10));
        });
        out.push([1, 2].filter((p) => places.includes(p)));
    });
    return out;
}

/**
 * 현장주소 셀 라인: 기본 주소 + 시공 특이사항(※) + 추가 주소 라인.
 * (.shipment-address-text 의 title 은 '기본 주소' 라벨이라 값이 아니므로 텍스트를 쓴다.)
 */
export function addressLines(td: Element | null): string[] {
    const out: string[] = [];
    if (!td) return out;
    const base = td.querySelector('.shipment-address-text');
    if (base) pushLine(out, base.textContent);
    td.querySelectorAll('.shipment-site-extra-static-text').forEach((el) => {
        const t = (el.textContent || '').replace(/\s+/g, ' ').trim();
        if (t) out.push('※ ' + t);
    });
    td.querySelectorAll('.shipment-site-extra-row').forEach((row) => {
        const input = row.querySelector<HTMLInputElement>('.site-extra-input');
        const view = row.querySelector('.site-extra-view');
        pushLine(out, input ? input.value : (view ? view.textContent : ''));
    });
    return out;
}

/** 품목마다 시공자 글(시공자 칸 data-ship-img-items — 사람이 갈린 주문만). 없거나 못 읽으면 null. */
export function itemWorkers(td: Element | null): string[] | null {
    const raw = td ? td.getAttribute('data-ship-img-items') : '';
    if (!raw) return null;
    try {
        const list: unknown = JSON.parse(raw);
        return Array.isArray(list) && list.length > 1 ? list.map((t) => String(t || '')) : null;
    } catch {
        return null;
    }
}
