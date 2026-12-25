/** 내용 칸을 누르면 그 아래에 기록 창을 받아 펼친다. */
import { highlightTimelineStatic } from './highlight';
import { closestOf } from './listen';
import { orderIdOf } from './orders';
import { applyChartTypeMemory } from './round-chart';

/** 기록을 저장하거나 고치거나 지운 뒤 서버가 주는 답. */
export interface TimelineAnswer {
  success?: boolean;
  message?: string;
  error?: string;
  /** 목록에 그대로 끼울 기록 한 줄. */
  html?: string;
  /** 표의 'AS 내용' 칸 전체. */
  cell_html?: string;
  state_text?: string;
  badge_html?: string;
  entry?: { id?: string | number };
  data?: { cell_html?: string };
}

const EDITING_WARNING = '수정 중인 기록이 있습니다. 이전 기록을 더 불러오면 수정 내용이 사라집니다. 계속할까요?';
const EXPAND_ROW = '<td colspan="12"><div class="as-tl-expand-body" data-loading="1">'
  + '<div class="text-muted small py-2">불러오는 중...</div></div></td>';

export async function fetchTimelineHtml(orderId: string, query = ''): Promise<string> {
  const res = await fetch('/erp/as/timeline/' + encodeURIComponent(orderId) + query, {
    headers: { Accept: 'text/html' }, credentials: 'same-origin',
  });
  if (!res.ok) throw new Error('HTTP ' + res.status);
  return res.text();
}

export function sendTimelineJson(url: string, method: 'POST' | 'PATCH', body: object): Promise<Response> {
  return fetch(url, {
    method, headers: { 'Content-Type': 'application/json' }, credentials: 'same-origin',
    body: JSON.stringify(body),
  });
}

/**
 * 저장 답을 읽는다. 400 · 403 답에도 사용자에게 보여 줄 글이 들어 있어 `res.ok` 로 먼저 끊지 않는다.
 * JSON 이 아닌 답(로그인 화면 · 502)이면 사람이 읽을 글로 바꿔 던진다.
 */
export async function readTimelineJson(res: Response): Promise<TimelineAnswer> {
  try {
    return await res.json() as TimelineAnswer;
  } catch {
    throw new Error(res.status === 401 || res.status === 403
      ? '권한이 없거나 세션이 만료되었습니다. 새로고침 후 다시 시도해주세요.'
      : '세션이 만료되었거나 서버 오류가 발생했습니다(HTTP ' + res.status + '). 새로고침 후 다시 시도해주세요.');
  }
}

/** 내용 칸은 글을 눌러도 열린다. 칸 안의 링크 · 입력 칸 · 다른 단추를 누른 것이면 null 이다. */
function pressedCell(event: Event): HTMLElement | null {
  const cell = closestOf(event, '.as-tl-cell');
  if (!cell || closestOf(event, 'a, input, select, textarea')) return null;
  const button = closestOf(event, 'button');
  return button && !button.matches('.as-tl-cell__expand, .as-tl-cell__empty') ? null : cell;
}

function addExpandRow(row: HTMLElement, orderId: string): HTMLElement | null {
  const tr = document.createElement('tr');
  tr.className = 'as-tl-expand-row';
  tr.dataset.orderId = orderId;
  tr.innerHTML = EXPAND_ROW;
  row.after(tr);
  const body = tr.querySelector<HTMLElement>('.as-tl-expand-body');
  // 표는 옆으로 밀리므로 실제로 보이는 폭을 재서 맞춘다. CSS 의 화면 폭으로 정하면 오른쪽이 잘린다.
  const seenWidth = row.closest('.erp-pro-table-wrapper')?.clientWidth;
  if (body && seenWidth) body.style.maxWidth = Math.min(720, seenWidth - 24) + 'px';
  return body;
}

async function fillExpandRow(body: HTMLElement, orderId: string): Promise<void> {
  try {
    body.innerHTML = await fetchTimelineHtml(orderId);
    body.dataset.loading = '';
    applyChartTypeMemory(body.querySelector<HTMLElement>('.as-rchart'));
    highlightTimelineStatic(body);
  } catch {
    body.innerHTML = '<div class="text-danger small py-2">타임라인을 불러오지 못했습니다.</div>';
  }
}

export function onCellClick(e: MouseEvent): void {
  const cell = pressedCell(e);
  const row = cell?.closest<HTMLElement>('tr[data-order-id]');
  const orderId = orderIdOf(cell);
  if (!row || !orderId) return;
  const next = row.nextElementSibling;
  if (next?.classList.contains('as-tl-expand-row')) {
    next.remove();
    return;
  }
  const body = addExpandRow(row, orderId);
  if (body) void fillExpandRow(body, orderId);
}

const draftOf = (body: HTMLElement): HTMLTextAreaElement | null =>
  body.querySelector<HTMLTextAreaElement>('.as-timeline__quick-add .as-timeline__text');

/** 기록 전부를 다시 받아 통째로 바꾼다. 아직 저장하지 않은 새 기록 글은 옮겨 준다. */
async function loadAllLogs(more: HTMLElement, body: HTMLElement, orderId: string): Promise<void> {
  const draft = draftOf(body)?.value;
  try {
    body.innerHTML = await fetchTimelineHtml(orderId, '?full=1');
    const nextDraft = draftOf(body);
    if (nextDraft && draft) nextDraft.value = draft;
    highlightTimelineStatic(body);
  } catch {
    more.textContent = '이전 기록을 불러오지 못했습니다.';
  }
}

export function onMoreLogs(e: MouseEvent): void {
  const more = closestOf(e, '.as-timeline__more');
  if (!more) return;
  const orderId = orderIdOf(more);
  const body = more.closest<HTMLElement>('.as-tl-expand-body')
    ?? more.closest<HTMLElement>('.erp-as-mobile-card__content')
    ?? more.closest('.as-timeline')?.parentElement;
  if (!orderId || !body) return;
  if (body.querySelector('.as-tl-item__edit-form') && !window.confirm(EDITING_WARNING)) return;
  void loadAllLogs(more, body, orderId);
}
