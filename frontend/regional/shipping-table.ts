/** 상차 그림으로 찍을 표를 만든다. */

const EXPORT_TABLE_WIDTH = 1520;
const EXPORT_TITLE_FONT_SIZE = '38px';
const EXPORT_HEADER_FONT_SIZE = '15px';
const EXPORT_BODY_FONT_SIZE = '20px';
const LINE_COLOR = '#111827';
const HEADER_BG = '#f3f4f6';

// 컬럼 정의: key(고정폭 px) — 주소는 잔여폭을 차지하는 가변 컬럼.
// 상차일/설치일은 한눈에 구분되도록 파스텔 배경(시스템 팔레트와 동일):
//  · 상차일 = 파스텔 블루(상차 알림 카드 테마색)  · 설치일 = 파스텔 앰버(웜 대비)
const COLUMNS = [
    { key: 'no', label: '번호', width: 70, align: 'center' },
    // 고객 셀은 이름 + 배지(AS·라홈시스템)가 붙어 고정폭 200px를 넘길 수 있다.
    // wrap:true = 넘치면 셀 안에서 줄바꿈(정보 손실 0). nowrap 유지 시 옆 셀 침범.
    { key: 'customer', label: '고객', width: 200, align: 'center', wrap: true },
    { key: 'address', label: '주소', width: 0, align: 'left', flex: true },
    { key: 'product', label: '제품', width: 340, align: 'left' },
    { key: 'shipping_date', label: '상차일', width: 150, align: 'center', bg: '#d1ecf1', headBg: '#bee5eb', textColor: '#0c5460' },
    { key: 'scheduled_date', label: '설치일', width: 150, align: 'center', bg: '#fff3cd', headBg: '#ffeaa7', textColor: '#856404' },
    { key: 'memo', label: '비고', width: 220, align: 'left' }
];

// 상차일 그룹 라벨 밴드 배경(옅은 인디고). 그룹 경계 + 날짜 안내 겸용.
const GROUP_HEADER_BG = '#eef2ff';

/**
 * 컬럼 실제 폭 계산: 주소(flex)는 잔여폭, 최소 360px.
 * @returns {Object} key -> px
 */
function computeWidths() {
    let fixed = 0;
    COLUMNS.forEach(function (c) {
        if (!c.flex) fixed += c.width;
    });
    const widths = {};
    COLUMNS.forEach(function (c) {
        widths[c.key] = c.flex ? Math.max(360, EXPORT_TABLE_WIDTH - fixed) : c.width;
    });
    return widths;
}

/**
 * 본문 td 공통 스타일(엑셀형: bottom + right, 첫 셀만 left).
 * 컬럼에 bg/textColor 가 있으면 파스텔 강조(상차일·설치일).
 * @param {HTMLTableCellElement} td
 * @param {number} idx
 * @param {Object} col
 */
function styleBodyCell(td, idx, col) {
    td.style.border = 'none';
    td.style.borderBottom = '1px solid ' + LINE_COLOR;
    td.style.borderRight = '1px solid ' + LINE_COLOR;
    if (idx === 0) td.style.borderLeft = '1px solid ' + LINE_COLOR;
    td.style.padding = '10px 8px';
    td.style.fontSize = EXPORT_BODY_FONT_SIZE;
    td.style.fontWeight = col.bg ? '700' : '600';
    td.style.color = col.textColor || LINE_COLOR;
    if (col.bg) td.style.backgroundColor = col.bg;
    td.style.verticalAlign = 'middle';
    td.style.textAlign = col.align;
    if (col.align === 'left' || col.wrap) {
        td.style.whiteSpace = 'normal';
        td.style.wordBreak = 'break-word';
        td.style.lineHeight = '1.35';
    } else {
        td.style.whiteSpace = 'nowrap';
    }
    // 고정폭(table-layout:fixed) 표에서 td 기본 overflow는 visible이라
    // 폭 초과분이 옆 셀 위에 그려진다. 마지막 방어선으로 항상 클립.
    td.style.overflow = 'hidden';
}

/**
 * 고객 셀: 이름(굵게) + 전화(작게) 2줄.
 * @param {Document} doc
 * @param {HTMLTableCellElement} td
 * @param {Object} row
 */
function fillCustomerCell(doc, td, row) {
    const nameDiv = doc.createElement('div');
    nameDiv.style.fontWeight = '700';
    if (row.is_as_schedule) {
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
        nameDiv.appendChild(doc.createElement('wbr'));
    }
    // 이름은 통째로 유지(중간 음절 분리 방지). 줄바꿈은 배지 경계에서만 —
    // <wbr>로 폭 0짜리 개행 기회를 명시해 배지가 통째로 다음 줄로 내려간다.
    const nameSpan = doc.createElement('span');
    nameSpan.textContent = row.customer || '-';
    nameSpan.style.whiteSpace = 'nowrap';
    nameDiv.appendChild(nameSpan);
    if (row.is_factory2) {
        nameDiv.appendChild(doc.createElement('wbr'));
        const f2 = doc.createElement('span');
        f2.textContent = '라홈시스템';
        f2.style.display = 'inline-block';
        f2.style.padding = '3px 8px';
        f2.style.marginLeft = '8px';
        f2.style.borderRadius = '4px';
        f2.style.border = '1px solid #d39e00';
        f2.style.backgroundColor = '#ffc107';
        f2.style.color = '#212529';
        f2.style.fontSize = '16px';
        f2.style.fontWeight = '800';
        f2.style.lineHeight = '1.15';
        f2.style.verticalAlign = 'middle';
        nameDiv.appendChild(f2);
    }
    td.appendChild(nameDiv);
    if (row.phone) {
        const phoneDiv = doc.createElement('div');
        phoneDiv.textContent = row.phone;
        phoneDiv.style.fontSize = '15px';
        phoneDiv.style.fontWeight = '500';
        phoneDiv.style.color = '#4b5563';
        phoneDiv.style.marginTop = '2px';
        td.appendChild(phoneDiv);
    }
}

/**
 * 상차일(YYYY-MM-DD) → 'N월 N일 상차' 라벨. 앞 0 제거.
 * 빈값/파싱 실패는 '상차일 미정'.
 * @param {string} shipDate
 * @returns {string}
 */
function formatShipDateLabel(shipDate) {
    if (!shipDate) return '상차일 미정';
    const parts = String(shipDate).split('-');
    if (parts.length < 3) return '상차일 미정';
    const month = Number(parts[1]);
    const day = Number(parts[2]);
    if (!month || !day) return '상차일 미정';
    return month + '월 ' + day + '일 상차';
}

/**
 * 상차일 그룹 맨 위 라벨 밴드 행. 한 셀이 표 전체폭을 span.
 * 그룹 구분(여백 대체) + 날짜 안내를 겸한다.
 * @param {Document} doc
 * @param {string} shipDate
 * @returns {HTMLTableRowElement}
 */
function buildGroupHeaderRow(doc, shipDate) {
    const tr = doc.createElement('tr');
    const td = doc.createElement('td');
    td.colSpan = COLUMNS.length;
    td.textContent = formatShipDateLabel(shipDate);
    td.style.backgroundColor = GROUP_HEADER_BG;
    td.style.color = LINE_COLOR;
    td.style.fontWeight = '800';
    td.style.fontSize = '24px';
    td.style.letterSpacing = '0.04em';
    td.style.padding = '12px 14px';
    td.style.textAlign = 'left';
    td.style.border = 'none';
    td.style.borderTop = '1px solid ' + LINE_COLOR;
    td.style.borderBottom = '1px solid ' + LINE_COLOR;
    td.style.borderLeft = '1px solid ' + LINE_COLOR;
    td.style.borderRight = '1px solid ' + LINE_COLOR;
    tr.appendChild(td);
    return tr;
}

/**
 * 수집한 값으로 캡처 전용 표를 새로 만든다(실측 규격 동일).
 * @param {Document} doc
 * @param {Array} rows
 * @param {string} titleText
 * @returns {HTMLTableElement}
 */
export function buildExportTable(doc, rows, titleText) {
    const widths = computeWidths();

    const table = doc.createElement('table');
    table.style.width = EXPORT_TABLE_WIDTH + 'px';
    table.style.minWidth = EXPORT_TABLE_WIDTH + 'px';
    table.style.maxWidth = EXPORT_TABLE_WIDTH + 'px';
    table.style.tableLayout = 'fixed';
    table.style.borderCollapse = 'collapse';
    table.style.borderSpacing = '0';
    table.style.backgroundColor = '#ffffff';
    table.style.border = '2px solid ' + LINE_COLOR;
    table.style.fontSize = EXPORT_BODY_FONT_SIZE;
    table.style.lineHeight = '1.35';

    const colgroup = doc.createElement('colgroup');
    COLUMNS.forEach(function (c) {
        const col = doc.createElement('col');
        col.style.width = widths[c.key] + 'px';
        colgroup.appendChild(col);
    });
    table.appendChild(colgroup);

    const thead = doc.createElement('thead');

    const titleRow = doc.createElement('tr');
    const titleCell = doc.createElement('th');
    titleCell.colSpan = COLUMNS.length;
    titleCell.textContent = titleText;
    titleCell.style.padding = '18px 14px';
    titleCell.style.fontSize = EXPORT_TITLE_FONT_SIZE;
    titleCell.style.fontWeight = '900';
    titleCell.style.letterSpacing = '0.12em';
    titleCell.style.textAlign = 'center';
    titleCell.style.backgroundColor = '#ffffff';
    titleCell.style.border = '2px solid ' + LINE_COLOR;
    titleCell.style.borderBottom = '0';
    titleRow.appendChild(titleCell);
    thead.appendChild(titleRow);

    const headerRow = doc.createElement('tr');
    COLUMNS.forEach(function (c) {
        const th = doc.createElement('th');
        th.textContent = c.label;
        th.style.backgroundColor = c.headBg || HEADER_BG;
        th.style.border = '1px solid ' + LINE_COLOR;
        th.style.color = c.textColor || LINE_COLOR;
        th.style.fontSize = EXPORT_HEADER_FONT_SIZE;
        th.style.fontWeight = '800';
        th.style.padding = '10px 8px';
        th.style.textAlign = 'center';
        th.style.verticalAlign = 'middle';
        th.style.whiteSpace = 'nowrap';
        headerRow.appendChild(th);
    });
    thead.appendChild(headerRow);
    table.appendChild(thead);

    const tbody = doc.createElement('tbody');
    let prevShippingDate = null;
    let dataNo = 0;
    rows.forEach(function (row) {
        const shipDate = row.shipping_date || '';
        // 상차일이 바뀌는 경계마다 라벨 밴드 행 삽입(첫 그룹 포함 — prev 초기값 null).
        // 같은 날짜 안에서는 밴드 없이 지역순으로 연속. 빈 상차일끼리는 같은 그룹.
        if (shipDate !== prevShippingDate) {
            tbody.appendChild(buildGroupHeaderRow(doc, shipDate));
        }
        prevShippingDate = shipDate;
        dataNo += 1;

        const tr = doc.createElement('tr');
        COLUMNS.forEach(function (c, idx) {
            const td = doc.createElement('td');
            styleBodyCell(td, idx, c);
            if (c.key === 'no') {
                td.textContent = String(dataNo);
                td.style.fontWeight = '700';
            } else if (c.key === 'customer') {
                fillCustomerCell(doc, td, row);
            } else if (c.key === 'memo') {
                td.textContent = row.memo || '';
                td.style.whiteSpace = 'pre-wrap';
            } else {
                td.textContent = row[c.key] || '';
            }
            tr.appendChild(td);
        });
        tbody.appendChild(tr);
    });
    table.appendChild(tbody);

    return table;
}
