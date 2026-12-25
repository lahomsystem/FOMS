/** 상차 그림으로 찍을 표를 만든다. */
import { buildBodyCell, EXPORT_BODY_FONT_SIZE, LINE_COLOR, type Column } from './shipping-cells';
import type { ShippingRow } from './shipping-rows';

const EXPORT_TABLE_WIDTH = 1520;
const EXPORT_TITLE_FONT_SIZE = '38px';
const EXPORT_HEADER_FONT_SIZE = '15px';
const HEADER_BG = '#f3f4f6';

// 상차일과 설치일은 헷갈리지 않게 바탕색을 달리한다.
const COLUMNS: Column[] = [
  { key: 'no', label: '번호', width: 70, align: 'center' },
  // 이름에 배지가 붙으면 폭을 넘을 수 있어 줄을 바꾸게 한다.
  { key: 'customer', label: '고객', width: 200, align: 'center', wrap: true },
  { key: 'address', label: '주소', width: 0, align: 'left', flex: true },
  { key: 'product', label: '제품', width: 340, align: 'left' },
  { key: 'shipping_date', label: '상차일', width: 150, align: 'center', bg: '#d1ecf1', headBg: '#bee5eb', textColor: '#0c5460' },
  { key: 'scheduled_date', label: '설치일', width: 150, align: 'center', bg: '#fff3cd', headBg: '#ffeaa7', textColor: '#856404' },
  { key: 'memo', label: '비고', width: 220, align: 'left' }
];

const GROUP_HEADER_BG = '#eef2ff';

/** 칸마다의 폭(px). 주소 칸은 남는 폭을 쓰되 360 보다 좁아지지 않는다. */
function computeWidths(): number[] {
  const fixed = COLUMNS.reduce((sum, c) => (c.flex ? sum : sum + c.width), 0);
  return COLUMNS.map((c) => (c.flex ? Math.max(360, EXPORT_TABLE_WIDTH - fixed) : c.width));
}

/** 앞의 0 을 떼고 '1월 5일 상차'처럼 적는다. 날짜로 읽을 수 없으면 '상차일 미정'이다. */
function formatShipDateLabel(shipDate: string): string {
  if (!shipDate) return '상차일 미정';
  const parts = String(shipDate).split('-');
  if (parts.length < 3) return '상차일 미정';
  const month = Number(parts[1]);
  const day = Number(parts[2]);
  if (!month || !day) return '상차일 미정';
  return month + '월 ' + day + '일 상차';
}

/** 상차일 묶음의 맨 위에서 날짜를 알리는 줄. */
function buildGroupHeaderRow(doc: Document, shipDate: string): HTMLElement {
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

function buildColgroup(doc: Document): HTMLElement {
  const colgroup = doc.createElement('colgroup');
  for (const width of computeWidths()) {
    const col = doc.createElement('col');
    col.style.width = width + 'px';
    colgroup.appendChild(col);
  }
  return colgroup;
}

function buildTitleRow(doc: Document, titleText: string): HTMLElement {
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
  return titleRow;
}

function buildHeaderRow(doc: Document): HTMLElement {
  const headerRow = doc.createElement('tr');
  for (const c of COLUMNS) {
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
  }
  return headerRow;
}

/** 상차일이 바뀔 때마다 날짜 줄을 끼운다. 첫 묶음에도 넣는다. */
function buildBody(doc: Document, rows: ShippingRow[]): HTMLElement {
  const tbody = doc.createElement('tbody');
  let prevShippingDate: string | null = null;
  rows.forEach((row, i) => {
    if (row.shipping_date !== prevShippingDate) tbody.appendChild(buildGroupHeaderRow(doc, row.shipping_date));
    prevShippingDate = row.shipping_date;
    const tr = doc.createElement('tr');
    tr.append(...COLUMNS.map((c, idx) => buildBodyCell(doc, row, i + 1, c, idx)));
    tbody.appendChild(tr);
  });
  return tbody;
}

/** 받은 차례 그대로 표를 만든다. 문서에 붙이는 일은 부른 쪽이 한다. */
export function buildExportTable(doc: Document, rows: ShippingRow[], titleText: string): HTMLTableElement {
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
  const thead = doc.createElement('thead');
  thead.append(buildTitleRow(doc, titleText), buildHeaderRow(doc));
  table.append(buildColgroup(doc), thead, buildBody(doc, rows));
  return table;
}
