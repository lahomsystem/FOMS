/** 기록 한 줄을 고치거나 지운다. */
import { isBusy, whileBusy } from './busy';
import { highlightTimelineStatic } from './highlight';
import { closestOf } from './listen';
import { orderIdOf } from './orders';
import { refreshRoundChart } from './round-chart';
import { errorText, messageOf } from './state';
import { replaceAsCellSummary, updateAsCellSummary } from './timeline-cell';
import { readTimelineJson, sendTimelineJson } from './timeline';

/** 고치거나 지울 기록 한 줄과, 그 줄이 든 기록 창. */
interface LogPlace {
  item: HTMLElement;
  timeline: HTMLElement;
  orderId: string;
  url: string;
}

const EDIT_FORM = '<textarea class="as-timeline__text erp-pro-input" rows="2" aria-label="기록 내용 수정"></textarea>'
  + '<button type="submit" class="btn btn-sm btn-primary as-timeline__submit">저장</button>'
  + '<button type="button" class="btn btn-sm btn-link as-tl-item__edit-cancel">취소</button>';

function placeOf(element: Element): LogPlace | null {
  const item = element.closest<HTMLElement>('.as-tl-item');
  const timeline = element.closest<HTMLElement>('.as-timeline, .as-rchart');
  const logId = item?.dataset.logId;
  const orderId = orderIdOf(timeline);
  if (!item || !timeline || !logId || !orderId) return null;
  const url = '/api/orders/' + encodeURIComponent(orderId) + '/as/log/' + encodeURIComponent(logId);
  return { item, timeline, orderId, url };
}

const isChart = (place: LogPlace): boolean => place.timeline.classList.contains('as-rchart');

async function deleteLog(place: LogPlace): Promise<void> {
  const res = await fetch(place.url + '/delete', { method: 'POST', credentials: 'same-origin' });
  const data = await readTimelineJson(res);
  if (!data.success) throw new Error(data.message || '삭제하지 못했습니다.');
  place.item.remove();
  replaceAsCellSummary(place.orderId, data.cell_html);
  if (isChart(place)) void refreshRoundChart(place.orderId);
}

export async function onLogDelete(e: MouseEvent): Promise<void> {
  const button = closestOf<HTMLButtonElement>(e, '.as-tl-item__delete');
  if (!button || isBusy(button)) return;
  const place = placeOf(button);
  if (!place || !window.confirm('이 기록을 삭제할까요? 목록에서 사라집니다.')) return;
  await whileBusy(button, button, () => deleteLog(place), (error) => {
    window.alert(messageOf(error) || '삭제하지 못했습니다.');
  });
}

/** 표의 내용 칸에 비치는 줄인지. 처음 접수한 글과 맨 위의 최근 기록만 비친다. */
function cellLineOf(item: HTMLElement): 'anchor' | 'recent' | null {
  if (item.closest('.as-timeline__anchor')) return 'anchor';
  return item.closest('.as-timeline__stream')?.firstElementChild === item ? 'recent' : null;
}

async function saveLogText(place: LogPlace, text: string): Promise<void> {
  const data = await readTimelineJson(await sendTimelineJson(place.url, 'PATCH', { text }));
  if (!data.success) throw new Error(data.message || '기록 수정 실패');
  if (isChart(place)) {
    await refreshRoundChart(place.orderId);
    return;
  }
  const parent = place.item.parentElement;
  const line = cellLineOf(place.item); // 줄을 바꾸고 나면 자리를 알 수 없어 먼저 본다.
  const html = data.html ?? '';
  place.item.outerHTML = html;
  if (parent) highlightTimelineStatic(parent);
  if (line) updateAsCellSummary(place.orderId, html, { line, countDelta: 0 });
}

/** 저장하지 못하면 고치던 글을 잃지 않게 칸을 열어 둔다. */
export async function submitLogEdit(form: HTMLElement | null): Promise<void> {
  if (!form || isBusy(form)) return;
  const place = placeOf(form);
  const text = form.querySelector<HTMLTextAreaElement>('.as-timeline__text')?.value.trim();
  if (!place || !text) return;
  const button = form.querySelector<HTMLButtonElement>('.as-timeline__submit');
  await whileBusy(form, button, () => saveLogText(place, text), (error) => {
    window.alert(errorText(error) || '기록 수정 중 오류');
  });
}

/** 고칠 글. 서식은 살리고, 찾는 말을 칠한 표시만 벗긴다. */
function editableHtml(body: Element): string {
  const copy = body.cloneNode(true) as Element;
  copy.querySelectorAll('mark.as-search-highlight').forEach((mark) => mark.replaceWith(...mark.childNodes));
  return copy.innerHTML.trim();
}

export function onLogEdit(e: MouseEvent): void {
  const item = closestOf(e, '.as-tl-item__edit')?.closest('.as-tl-item');
  const body = item?.querySelector<HTMLElement>('.as-tl-item__body');
  if (!item || !body || item.querySelector('.as-tl-item__edit-form')) return;
  const form = document.createElement('form');
  form.className = 'as-tl-item__edit-form';
  form.setAttribute('data-foms-erp-no-shell', ''); // 셸이 이 양식을 화면 이동으로 여기지 않게 한다.
  form.innerHTML = EDIT_FORM;
  body.hidden = true;
  body.after(form);
  const text = form.querySelector<HTMLTextAreaElement>('.as-timeline__text');
  if (!text) return;
  text.value = editableHtml(body);
  text.focus();
}

export function onLogEditCancel(e: MouseEvent): void {
  const item = closestOf(e, '.as-tl-item__edit-cancel')?.closest('.as-tl-item');
  const form = item?.querySelector('.as-tl-item__edit-form');
  if (!item || !form) return;
  form.remove();
  const body = item.querySelector<HTMLElement>('.as-tl-item__body');
  if (body) body.hidden = false;
}
