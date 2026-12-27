/** 가운데 뜨는 확인 창. 확인을 눌러야 닫힌다. */

import { html, setHtml } from '../../shell/html';
import { type AlertData, deepLink, MEASURE_KIND, safeOrderUrl, shortTime } from './drawing-alert-data';

export const ROOT_ID = 'foms-drawing-alert';

const MARKUP = html`
  <div class="foms-drawing-alert__card">
    <p class="foms-drawing-alert__kicker" data-role="kicker">도면 수정 요청</p>
    <h2 class="foms-drawing-alert__title" id="${ROOT_ID}-title" data-role="title"></h2>
    <p class="foms-drawing-alert__body" data-role="message"></p>
    <p class="foms-drawing-alert__meta" data-role="meta"></p>
    <div class="foms-drawing-alert__acts">
      <button type="button" class="foms-drawing-alert__btn foms-drawing-alert__btn--primary" data-role="ack">확인했습니다</button>
      <a class="foms-drawing-alert__btn" data-role="open" href="#">작업실에서 열기</a>
    </div>
  </div>`;

const part = <T extends Element = HTMLElement>(root: Element, role: string): T => root.querySelector<T>(`[data-role="${role}"]`)!;

export function ensureRoot(acknowledge: (root: HTMLElement, close: boolean) => void): HTMLElement {
  const found = document.getElementById(ROOT_ID);
  if (found) return found;
  const root = document.createElement('div');
  root.id = ROOT_ID;
  root.className = 'foms-drawing-alert';
  root.setAttribute('role', 'dialog');
  root.setAttribute('aria-modal', 'true');
  root.setAttribute('aria-labelledby', `${ROOT_ID}-title`);
  root.hidden = true;
  setHtml(root, MARKUP);
  document.body.appendChild(root);

  part(root, 'ack').addEventListener('click', () => { acknowledge(root, true); });
  // 링크를 눌렀으면 본 것이니 옮겨 가기 전에 확인으로 적는다.
  part(root, 'open').addEventListener('click', () => { acknowledge(root, false); });
  return root;
}

/** 당일 실측 긴급 추가. 서버 값이라도 HTML 로 읽지 않는다. */
function fillMeasure(root: HTMLElement, data: AlertData): string {
  part(root, 'kicker').textContent = '긴급 실측 추가';
  part(root, 'title').textContent = `오늘 ${data.time || ''} 실측 — ${data.customer_name || ''}`;
  // 빈 칸은 빼고 잇는다. 담당이 비면 '· 담당' 글자만 남는다.
  part(root, 'message').textContent = [data.area, data.manager ? `담당 ${data.manager}` : ''].filter(Boolean).join(' · ');
  part(root, 'meta').textContent = [data.added_by ? `${data.added_by} 추가` : '', shortTime(data.added_at)].filter(Boolean).join(' · ');
  part(root, 'open').textContent = '실측 카드 열기';
  return safeOrderUrl(data.order_url);
}

function fillDrawing(root: HTMLElement, data: AlertData): string {
  part(root, 'kicker').textContent = data.title || '도면 수정 요청';
  const orderId = data.order_id || data.orderId;
  // 번호만으로는 어느 집인지 모른다.
  const customer = String(data.customer_name || '').trim();
  const label = orderId ? `주문 #${orderId}${customer ? ` (${customer})` : ''} ` : '';
  part(root, 'title').textContent = `${label}도면을 고쳐야 합니다`;
  const lines = String(data.message || '').split('\n');
  setHtml(part(root, 'message'), html`${lines.map((line, i) => (i ? html`<br>${line}` : html`${line}`))}`);
  const who = data.created_by_name || data.actor_name || '';
  part(root, 'meta').textContent = who ? `${who} 요청` : '';
  part(root, 'open').textContent = '작업실에서 열기';
  return deepLink(data);
}

export function fill(root: HTMLElement, data: AlertData): void {
  const href = data.alert_kind === MEASURE_KIND ? fillMeasure(root, data) : fillDrawing(root, data);
  const openLink = part(root, 'open');
  root.dataset.kind = data.alert_kind || 'drawing';
  openLink.setAttribute('href', href || '#');
  openLink.hidden = !href;
}
