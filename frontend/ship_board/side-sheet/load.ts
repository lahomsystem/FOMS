/** 누른 줄의 세부를 받아 창에 넣는다. */
import { setHtml } from '../../shell/html';
import { serverPart } from '../lib/server-part';
import { drawerBody, opened, say, showDrawer } from './drawer';
import { fitForPc } from './for-pc';

/** 주소에 그 값이 아직 없을 때만 붙인다. */
function withValue(url: string, name: string, value: string): string {
  if (!value || url.includes(`${name}=`)) return url;
  return `${url}${url.includes('?') ? '&' : '?'}${name}=${encodeURIComponent(value)}`;
}

/** 보고 있는 날짜와 PC 표시를 붙인다. 서버는 PC 표시가 있을 때만 '준비' 칸을 그린다. */
function sheetUrl(row: HTMLElement): string {
  const url = row.getAttribute('data-foms-sheet-url') ?? '';
  const date = document.getElementById('shipment-dashboard-config')?.getAttribute('data-selected-date') ?? '';
  return withValue(withValue(url, 'date', date), 'face', 'pc');
}

function retry(): void {
  if (opened.row) void load(opened.row);
}

async function load(row: HTMLElement): Promise<void> {
  opened.turn += 1;
  const { turn } = opened;
  const isLate = (): boolean => turn !== opened.turn || opened.row !== row;
  say('불러오는 중이에요…');
  try {
    const response = await fetch(sheetUrl(row), { credentials: 'same-origin', headers: { 'X-Requested-With': 'XMLHttpRequest' } });
    if (!response.ok) throw new Error(`HTTP ${response.status}`);
    const sheet = await serverPart(response);
    if (isLate()) return;
    const body = drawerBody();
    setHtml(body, sheet);
    fitForPc(body);
  } catch (error) {
    console.error('[pc-ship-sheet] 세부 불러오기 실패:', error);
    if (!isLate()) say('세부를 못 불러왔어요', retry);
  }
}

export function openDrawer(row: HTMLElement): void {
  showDrawer(row);
  void load(row);
}
