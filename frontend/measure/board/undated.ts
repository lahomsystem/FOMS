/** 실측일이 정해지지 않은 주문을 창에 띄운다. */

import { getReply } from '../../shell/api';
import { html, setHtml } from '../../shell/html';
import type { Html } from '../../shell/html';
import { showModal } from '../../shell/shared-scripts';

type UndatedRow = {
  id: number; customer_name?: string; phone?: string; address?: string; manager_name?: string; status_label?: string;
  received_date?: string; product?: string; is_regional?: boolean; is_self_measurement?: boolean; edit_url?: string;
};
type UndatedList = {
  rows?: UndatedRow[]; total?: number; count?: number; truncated?: boolean; display_cap?: number; scan_capped?: boolean;
};

const FAILED = '실측일 미정 목록을 불러오지 못했습니다.';
const PARTS = ['error', 'result', 'empty', 'truncated', 'loading'] as const;

function setText(part: string, text: string): void {
  const el = document.getElementById(`undated-${part}`);
  if (el) el.textContent = text;
}

/** 적은 것만 보이고 나머지는 감춘다. */
function showOnly(...shown: (typeof PARTS)[number][]): void {
  PARTS.forEach((part) => {
    document.getElementById(`undated-${part}`)?.classList.toggle('d-none', !shown.includes(part));
  });
}

/** 비었을 때만 줄표로 적는다. 0 은 값이다. */
const orDash = (value: string | undefined): string => (value == null || value === '' ? '-' : value);

function rowHtml(row: UndatedRow): Html {
  const badge = (shown: boolean | undefined, label: string, color: string): Html | string =>
    shown ? html`<span class="badge ${color} text-white ms-1">${label}</span>` : '';
  // 주소는 서버가 만들어 준 것을 그대로 쓴다.
  const edit = row.edit_url
    ? html`<a href="${row.edit_url}" target="_blank" rel="noopener" class="btn btn-sm btn-outline-primary" title="주문 수정 (새 탭)"><i class="fas fa-edit"></i></a>`
    : '-';
  return html`<tr>
    <td>#${row.id}</td><td>${orDash(row.customer_name)}</td><td>${orDash(row.phone)}</td><td>${orDash(row.address)}</td>
    <td>${orDash(row.manager_name)}</td>
    <td>${orDash(row.status_label)}${badge(row.is_regional, '지방', 'bg-success')}${badge(row.is_self_measurement, '자가실측', 'bg-info')}</td>
    <td>${orDash(row.received_date)}</td><td>${orDash(row.product)}</td><td>${edit}</td></tr>`;
}

/** 다 보여 주지 못했으면 그 까닭을 적는다. */
function shortText(list: UndatedList): string {
  const parts: string[] = [];
  if (list.truncated) {
    parts.push(`전체 ${String(list.total)}건 중 ${String(list.display_cap)}건만 표시됩니다. 검색어나 담당자로 범위를 줄여 주세요.`);
  }
  if (list.scan_capped) parts.push('(조회 대상이 많아 일부만 검사했습니다.)');
  return parts.join(' ');
}

function render(list: UndatedList): void {
  const rows = list.rows ?? [];
  // 줄여서 보여 줄 때도 배지에는 모두 몇 건인지 적는다.
  setText('count-badge', `${String(list.total ?? list.count ?? 0)}건`);
  const short = shortText(list);
  setText('truncated', short);
  const tbody = document.getElementById('undated-tbody');
  if (tbody) setHtml(tbody, html`${rows.map(rowHtml)}`);
  showOnly(rows.length ? 'result' : 'empty', ...(short ? ['truncated' as const] : []));
}

function refusalText(response: Response, body: { error?: unknown } | null): string {
  if (response.status === 401 || response.status === 403) return '로그인이 만료되었습니다. 새로고침 후 다시 시도해 주세요.';
  if (!response.ok) return `${FAILED} (HTTP ${String(response.status)})`;
  if (!body) return '실측일 미정 목록 응답을 읽지 못했습니다. 새로고침 후 다시 시도해 주세요.';
  return body.error ? String(body.error) : FAILED;
}

/** 지금 화면의 검색어 · 담당자 조건으로 목록을 불러온다. */
async function load(search: string, manager: string): Promise<void> {
  showOnly('loading');
  setText('count-badge', '…');
  setText('meta', `조회 조건: 검색어 ${search || '-'} / 담당자 ${manager || '-'}`);

  const params = new URLSearchParams();
  if (search) params.set('q', search);
  if (manager) params.set('manager_filter', manager);
  // 내 것만 보기는 주소에 적혀 있을 때만 넘긴다. 없으면 서버가 쿠키를 보고 화면과 똑같이 정한다.
  const mine = new URLSearchParams(window.location.search).get('mine');
  if (mine !== null) params.set('mine', mine);

  const reply = await getReply<UndatedList>(
    `/api/erp/measurement/undated?${params.toString()}`, refusalText, `${FAILED} 인터넷 연결을 확인해 주세요.`
  );
  if (reply.ok) {
    render(reply.data);
    return;
  }
  setText('count-badge', '-');
  setText('error', reply.message);
  showOnly('error');
}

/** 실측일 미정 단추를 잇는다. */
export function startUndated(managerFilter: string): void {
  const modal = document.getElementById('undatedMeasurementModal');
  const buttons = document.querySelectorAll<HTMLElement>('#btn-undated-measurement, [data-undated-trigger="measurement"]');
  if (!modal) return;
  const search = buttons[0]?.dataset.undatedQ ?? '';
  buttons.forEach((button) => {
    button.addEventListener('click', () => {
      showModal(modal);
      void load(search, managerFilter);
    });
  });
}
