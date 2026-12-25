/** 상차 그림 표의 본문 칸을 꾸민다. */
import type { ShippingRow } from './shipping-rows';

export const EXPORT_BODY_FONT_SIZE = '20px';
export const LINE_COLOR = '#111827';

export interface Column {
  key: 'no' | 'customer' | 'address' | 'product' | 'shipping_date' | 'scheduled_date' | 'memo';
  label: string;
  /** 폭(px). `flex` 칸은 0 으로 적고 남는 폭을 준다. */
  width: number;
  align: 'left' | 'center';
  flex?: boolean;
  /** 폭을 넘으면 칸 안에서 줄을 바꾼다. */
  wrap?: boolean;
  bg?: string;
  headBg?: string;
  textColor?: string;
}

const BADGE_STYLE = {
  display: 'inline-block',
  padding: '3px 8px',
  borderRadius: '4px',
  fontSize: '16px',
  fontWeight: '800',
  lineHeight: '1.15',
  verticalAlign: 'middle',
};
const AS_BADGE_STYLE = {
  minWidth: '34px',
  marginRight: '8px',
  border: '1px solid #b02a37',
  backgroundColor: '#dc3545',
  color: '#ffffff',
};
const FACTORY2_BADGE_STYLE = {
  marginLeft: '8px',
  border: '1px solid #d39e00',
  backgroundColor: '#ffc107',
  color: '#212529',
};

/** 본문 칸이 함께 쓰는 모양. 왼쪽 선은 첫 칸에만 긋는다. */
function styleBodyCell(td: HTMLElement, idx: number, col: Column): void {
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
  // 폭이 정해진 표에서는 넘친 글이 옆 칸 위에 그려진다. 그러지 않게 잘라 낸다.
  td.style.overflow = 'hidden';
}

function badge(doc: Document, text: string, look: Partial<CSSStyleDeclaration>): HTMLElement {
  const span = doc.createElement('span');
  span.textContent = text;
  Object.assign(span.style, BADGE_STYLE, look);
  return span;
}

/** 이름과 배지. 이름은 가운데가 끊기지 않게 하고, 줄은 배지 앞뒤(<wbr>)에서만 바꾼다. */
function nameLine(doc: Document, row: ShippingRow): HTMLElement {
  const line = doc.createElement('div');
  line.style.fontWeight = '700';
  if (row.is_as_schedule) line.append(badge(doc, 'AS', AS_BADGE_STYLE), doc.createElement('wbr'));
  const name = doc.createElement('span');
  name.textContent = row.customer || '-';
  name.style.whiteSpace = 'nowrap';
  line.append(name);
  if (row.is_factory2) line.append(doc.createElement('wbr'), badge(doc, row.factory2_label, FACTORY2_BADGE_STYLE));
  return line;
}

function phoneLine(doc: Document, phone: string): HTMLElement {
  const line = doc.createElement('div');
  line.textContent = phone;
  line.style.fontSize = '15px';
  line.style.fontWeight = '500';
  line.style.color = '#4b5563';
  line.style.marginTop = '2px';
  return line;
}

function fillCustomerCell(doc: Document, td: HTMLElement, row: ShippingRow): void {
  td.append(nameLine(doc, row));
  if (row.phone) td.append(phoneLine(doc, row.phone));
}

/** 본문 칸 하나. `no` 는 상차일 묶음과 상관없이 처음부터 이어 세는 번호다. */
export function buildBodyCell(doc: Document, row: ShippingRow, no: number, col: Column, idx: number): HTMLElement {
  const td = doc.createElement('td');
  styleBodyCell(td, idx, col);
  if (col.key === 'no') {
    td.textContent = String(no);
    td.style.fontWeight = '700';
  } else if (col.key === 'customer') {
    fillCustomerCell(doc, td, row);
  } else {
    td.textContent = row[col.key];
    if (col.key === 'memo') td.style.whiteSpace = 'pre-wrap';
  }
  return td;
}
