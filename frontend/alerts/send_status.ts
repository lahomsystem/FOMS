/** 영업 직원마다 휴대폰 알림을 받을 수 있는지 보여 주는 표. */

type Row = Record<string, unknown> & { active_subscriptions?: number };

interface Answer {
  success?: boolean;
  error?: string;
  data?: { rows?: Row[] };
}

const STATUS_URL = '/erp/api/notifications/push/subscriptions-status?team=SALES';
const COLUMNS = [
  { key: 'name', label: '이름' },
  { key: 'username', label: '아이디' },
  { key: 'team', label: '팀' },
  { key: 'active_subscriptions', label: '구독 기기' },
  { key: 'platform', label: '기기' },
  { key: 'permission_state', label: '권한' },
  { key: 'last_seen_at', label: '마지막 접속' },
  { key: 'last_push_at', label: '마지막 발송' },
];

function areaEl(): HTMLElement | null {
  return document.querySelector('[data-push-status-table]');
}

function showMessage(text: string): void {
  const area = areaEl();
  if (!area) return;
  area.innerHTML = '';
  const p = document.createElement('p');
  p.className = 'text-muted small mb-0';
  p.setAttribute('data-push-status-message', '');
  p.textContent = text;
  area.appendChild(p);
}

function cellText(row: Row, key: string): string {
  const value = row[key];
  if (value === null || value === undefined || value === '') return '-';
  return String(value);
}

function buildTable(rows: Row[]): HTMLTableElement {
  const table = document.createElement('table');
  table.className = 'table table-sm table-hover align-middle mb-0';
  const headRow = table.createTHead().insertRow();
  COLUMNS.forEach(({ label }) => {
    const th = document.createElement('th');
    th.scope = 'col';
    th.textContent = label;
    headRow.appendChild(th);
  });
  const tbody = table.createTBody();
  rows.forEach((row) => {
    const tr = tbody.insertRow();
    // 구독 기기가 없으면 휴대폰 알림을 못 받는 사람이라 눈에 띄게 한다.
    if (!row.active_subscriptions) tr.className = 'table-warning';
    COLUMNS.forEach(({ key }) => { tr.insertCell().textContent = cellText(row, key); });
  });
  return table;
}

async function fetchRows(): Promise<Row[]> {
  const res = await fetch(STATUS_URL, { headers: { Accept: 'application/json' }, credentials: 'same-origin' });
  const answer = await res.json() as Answer | null;
  if (!res.ok || !answer?.success) throw new Error(answer?.error || `HTTP ${res.status}`);
  return answer.data?.rows || [];
}

export async function loadStatus(): Promise<void> {
  const area = areaEl();
  if (!area) return;
  showMessage('불러오는 중...');
  try {
    const rows = await fetchRows();
    if (!rows.length) {
      showMessage('영업팀 활성 사용자가 없습니다.');
      return;
    }
    const table = buildTable(rows);
    area.innerHTML = '';
    area.appendChild(table);
  } catch (err) {
    console.error('[push-status] load failed', err);
    showMessage('구독 상태를 불러오지 못했습니다.');
  }
}

export function onReloadClick(e: MouseEvent): void {
  if (!(e.target as Element | null)?.closest?.('[data-push-status-reload]')) return;
  e.preventDefault();
  void loadStatus();
}
