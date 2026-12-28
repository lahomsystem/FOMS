/** 지금 쪽의 목록을 CSV 파일로 내려받는다. 조건 전체가 아니라 화면에 있는 줄만 담는다. */

import { make } from '../lib/dom';
import { formatCount } from '../lib/money';
import { NAVER_STATUS } from './model';
import type { Board, Row } from './model';
import { showNotice } from './view';

const HEADERS = [
  '주문번호', '고객명', '채널', '완료일', '출고가', '예약금', '예약금확인',
  '잔금', '과입금', '잔금확인', '경과일', '현금영수증', '차감청구',
];

function escapeCell(value: unknown): string {
  const text = value === null || value === undefined ? '' : String(value);
  return /[",\r\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text;
}

function line(row: Row, showChannelColumn: boolean): string {
  const cells: unknown[] = [
    row.order_id, row.customer_name, row.channel_label, row.completion_date,
    row.shipping_price,
    row.deposit,
    row.deposit_confirmed ? 'Y' : 'N',
    row.balance,
    row.overpaid || 0,
    row.paid ? 'Y' : 'N',
    row.elapsed_days,
    row.cash_receipt_state,
    row.settlement_issued ? '청구완료' : '대기',
  ];
  if (showChannelColumn) cells.push(NAVER_STATUS[row.naver_settlement?.status || '']?.text || '');
  return cells.map(escapeCell).join(',');
}

function download(name: string, text: string): void {
  const url = URL.createObjectURL(new Blob([text], { type: 'text/csv;charset=utf-8' }));
  const link = make('a');
  link.href = url;
  link.download = name;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
}

export function exportCsv(board: Board): void {
  const data = board.data;
  const rows = data?.rows || [];
  if (!data || !rows.length) {
    showNotice(board.root, 'error', '내보낼 행이 없습니다.', '조건에 맞는 주문이 없습니다.');
    return;
  }
  const headers = board.showChannelColumn ? [...HEADERS, '네이버 정산'] : HEADERS;
  const lines = [headers.join(','), ...rows.map((row) => line(row, board.showChannelColumn))];
  // 맨 앞의 표식(BOM)이 있어야 엑셀이 한글을 깨뜨리지 않고 연다.
  download(`정산수금_현재페이지_${data.as_of || ''}_p${data.page || 1}.csv`, `\uFEFF${lines.join('\r\n')}`);
  showNotice(board.root, 'ok', 'CSV 를 내려받았습니다.',
    `현재 페이지 ${formatCount(rows.length)}건만 담겨 있습니다(조건 전체 ${formatCount(data.total_count)}건 중).`);
}
