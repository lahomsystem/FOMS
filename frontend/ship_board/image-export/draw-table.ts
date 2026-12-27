/** 읽은 줄로 그림에 쓸 표를 새로 그린다. 제목 · 합계 · 칸 이름 · 시공팀 띠 · 주문 줄의 차례다. */
import { EXPORT_BODY_FONT_SIZE, LINE_COLOR } from './fill-cells';
import type { ExportRow } from './read-rows';
import type { Column } from './work-rows';
import { COLUMNS, buildWorkRows } from './work-rows';

const EXPORT_TABLE_WIDTH = 1900;
const EXPORT_TITLE_FONT_SIZE = '38px';
const EXPORT_HEADER_FONT_SIZE = '15px';

const HEADER_BG = '#f3f4f6';
// 시공팀 그룹 밴드 배경(옅은 인디고) — 지방 대시보드 GROUP_HEADER_BG 와 동일.
const GROUP_HEADER_BG = '#eef2ff';
const ADDRESS_MIN_WIDTH = 360;

/** 주소 칸은 나머지 칸이 쓰고 남은 너비를 다 쓴다. */
function columnWidth(column: Column): number {
    if (column.key !== 'address') return column.width;
    const fixed = COLUMNS.reduce((sum, c) => sum + c.width, 0);
    return Math.max(ADDRESS_MIN_WIDTH, EXPORT_TABLE_WIDTH - fixed);
}

/** 시공팀 그룹 밴드 행(표 전체폭 span). */
function buildGroupHeaderRow(doc: Document, label: string): HTMLElement {
    const tr = doc.createElement('tr');
    const td = doc.createElement('td');
    td.colSpan = COLUMNS.length;
    td.textContent = label;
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

/** 표 바깥 테두리와 칸 너비. */
function buildFrame(doc: Document): HTMLTableElement {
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
    COLUMNS.forEach((c) => {
        const col = doc.createElement('col');
        col.style.width = columnWidth(c) + 'px';
        colgroup.appendChild(col);
    });
    table.appendChild(colgroup);
    return table;
}

/** 표 너비를 다 쓰는 머리 줄 하나. 꾸미기는 부르는 쪽이 한다. */
function buildWideHead(doc: Document, text: string): { row: HTMLElement; cell: HTMLElement } {
    const row = doc.createElement('tr');
    const cell = doc.createElement('th');
    cell.colSpan = COLUMNS.length;
    cell.textContent = text;
    row.appendChild(cell);
    return { row, cell };
}

function buildTitleRow(doc: Document, titleText: string): HTMLElement {
    const { row, cell } = buildWideHead(doc, titleText);
    cell.style.padding = '18px 14px';
    cell.style.fontSize = EXPORT_TITLE_FONT_SIZE;
    cell.style.fontWeight = '900';
    cell.style.letterSpacing = '0.12em';
    cell.style.textAlign = 'center';
    cell.style.backgroundColor = '#ffffff';
    cell.style.border = '2px solid ' + LINE_COLOR;
    cell.style.borderBottom = '0';
    return row;
}

function buildSummaryRow(doc: Document, summaryText: string): HTMLElement {
    const { row, cell } = buildWideHead(doc, summaryText);
    cell.style.padding = '8px 14px 14px';
    cell.style.fontSize = '22px';
    cell.style.fontWeight = '800';
    cell.style.textAlign = 'center';
    cell.style.color = LINE_COLOR;
    cell.style.backgroundColor = '#ffffff';
    cell.style.border = '2px solid ' + LINE_COLOR;
    cell.style.borderTop = '0';
    cell.style.borderBottom = '0';
    return row;
}

function buildColumnNames(doc: Document): HTMLElement {
    const headerRow = doc.createElement('tr');
    COLUMNS.forEach((c) => {
        const th = doc.createElement('th');
        th.textContent = c.label;
        th.style.backgroundColor = HEADER_BG;
        th.style.border = '1px solid ' + LINE_COLOR;
        th.style.color = LINE_COLOR;
        th.style.fontSize = EXPORT_HEADER_FONT_SIZE;
        th.style.fontWeight = '800';
        th.style.padding = '10px 8px';
        th.style.textAlign = 'center';
        th.style.verticalAlign = 'middle';
        th.style.whiteSpace = 'nowrap';
        headerRow.appendChild(th);
    });
    return headerRow;
}

/** 읽은 줄로 그림에 쓸 표를 새로 만든다. 상차 합계가 없으면 그 줄을 뺀다. */
export function buildExportTable(doc: Document, items: ExportRow[], titleText: string, summaryText: string): HTMLTableElement {
    const table = buildFrame(doc);

    const thead = doc.createElement('thead');
    thead.appendChild(buildTitleRow(doc, titleText));
    if (summaryText) thead.appendChild(buildSummaryRow(doc, summaryText));
    thead.appendChild(buildColumnNames(doc));
    table.appendChild(thead);

    const tbody = doc.createElement('tbody');
    let dataNo = 0;
    items.forEach((item) => {
        if (item.group) {
            tbody.appendChild(buildGroupHeaderRow(doc, item.label));
            return;
        }
        dataNo += 1;
        for (const row of buildWorkRows(doc, item, dataNo)) tbody.appendChild(row);
    });
    table.appendChild(tbody);

    return table;
}
