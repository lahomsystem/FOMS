/** 그림에 쓸 표의 칸을 채우고 꾸민다. 그림은 화면 CSS 를 쓰지 않아 모양을 칸마다 적는다. */
import type { WorkRow } from './read-rows';

export const EXPORT_BODY_FONT_SIZE = '20px';
export const LINE_COLOR = '#111827';

// 상차 공장 칩 색 — static/css/components/foms-load-pick.css 의 .ship-load-chip.is-f1 / .is-f2 와 같은 값.
const LOAD_CHIP_STYLE: Partial<Record<number, { bg: string; fg: string; ring: string }>> = {
    1: { bg: '#fdf4ff', fg: '#a21caf', ring: '#f0abfc' },
    2: { bg: '#ecfeff', fg: '#0e7490', ring: '#67e8f9' }
};

/** 상차 셀 채우기: 제품 줄마다 한 줄, 공장 칩(화면 칩과 같은 색). */
export function fillLoadCell(doc: Document, td: HTMLElement, lines: number[][]): void {
    lines.forEach((places) => {
        const div = doc.createElement('div');
        div.style.minHeight = '27px';
        places.forEach((p) => {
            const st = LOAD_CHIP_STYLE[p];
            if (!st) return;
            const chip = doc.createElement('span');
            chip.textContent = String(p);
            chip.style.display = 'inline-block';
            chip.style.minWidth = '26px';
            chip.style.margin = '0 2px';
            chip.style.padding = '0 6px';
            chip.style.borderRadius = '7px';
            chip.style.backgroundColor = st.bg;
            chip.style.color = st.fg;
            chip.style.border = '2px solid ' + st.ring;
            chip.style.fontSize = '17px';
            chip.style.fontWeight = '800';
            chip.style.lineHeight = '1.3';
            div.appendChild(chip);
        });
        td.appendChild(div);
    });
}

/** 본문 td 공통 스타일(엑셀형: bottom + right, 첫 셀만 left). */
export function styleBodyCell(td: HTMLElement, idx: number, align: string): void {
    td.style.border = 'none';
    td.style.borderBottom = '1px solid ' + LINE_COLOR;
    td.style.borderRight = '1px solid ' + LINE_COLOR;
    if (idx === 0) td.style.borderLeft = '1px solid ' + LINE_COLOR;
    td.style.padding = '10px 8px';
    td.style.fontSize = EXPORT_BODY_FONT_SIZE;
    td.style.fontWeight = '600';
    td.style.color = LINE_COLOR;
    td.style.verticalAlign = 'middle';
    td.style.textAlign = align;
    td.style.whiteSpace = 'normal';
    td.style.wordBreak = 'break-word';
    td.style.lineHeight = '1.35';
}

/** 고객 셀: (AS 뱃지 +) 이름 굵게 + 전화 작게. */
export function fillCustomerCell(doc: Document, td: HTMLElement, row: WorkRow): void {
    const nameDiv = doc.createElement('div');
    nameDiv.style.fontWeight = '700';
    if (row.is_as) {
        const badge = doc.createElement('span');
        badge.textContent = 'AS';
        badge.style.display = 'inline-block';
        badge.style.minWidth = '34px';
        badge.style.padding = '3px 8px';
        badge.style.marginRight = '8px';
        badge.style.borderRadius = '4px';
        badge.style.border = '1px solid #b02a37';
        badge.style.backgroundColor = '#dc3545';
        badge.style.color = '#ffffff';
        badge.style.fontSize = '16px';
        badge.style.fontWeight = '800';
        badge.style.lineHeight = '1.15';
        badge.style.verticalAlign = 'middle';
        nameDiv.appendChild(badge);
    }
    nameDiv.appendChild(doc.createTextNode(row.customer.name || '-'));
    td.appendChild(nameDiv);
    if (row.customer.phone) {
        const phoneDiv = doc.createElement('div');
        phoneDiv.textContent = row.customer.phone;
        phoneDiv.style.fontSize = '15px';
        phoneDiv.style.fontWeight = '500';
        phoneDiv.style.color = '#4b5563';
        phoneDiv.style.marginTop = '2px';
        td.appendChild(phoneDiv);
    }
    if (row.customer.days) {
        const daysDiv = doc.createElement('div');
        daysDiv.textContent = row.customer.days;
        daysDiv.style.fontSize = '16px';
        daysDiv.style.fontWeight = '700';
        daysDiv.style.color = '#1d4ed8';
        daysDiv.style.marginTop = '2px';
        td.appendChild(daysDiv);
    }
}

/** 여러 라인을 줄바꿈된 div 로 채운다. */
export function fillLinesCell(doc: Document, td: HTMLElement, lines: string[]): void {
    lines.forEach((line) => {
        const div = doc.createElement('div');
        div.textContent = line;
        td.appendChild(div);
    });
}

/** 제품 셀: AS 자재 라벨 줄('[자재]')만 작게·회색 강조, 나머지는 본문 스타일. */
export function fillProductCell(doc: Document, td: HTMLElement, lines: string[]): void {
    lines.forEach((line) => {
        const div = doc.createElement('div');
        div.textContent = line;
        if (line === '[자재]') {
            div.style.fontWeight = '800';
            div.style.fontSize = '16px';
            div.style.color = '#6b7280';
        }
        td.appendChild(div);
    });
}
