/** 기록을 새로 적는다. */
import { submitBillingDecision } from './billing-decision';
import { isBusy, whileBusy } from './busy';
import { dockController, dockFiles, renderDockPreview } from './chart-dock';
import { uploadAsLogFiles } from './chart-upload';
import { highlightTimelineStatic } from './highlight';
import { closestOf } from './listen';
import { submitLogEdit } from './log-edit';
import { orderIdOf } from './orders';
import { asKindOf } from './outside';
import { refreshRoundChart } from './round-chart';
import { errorText } from './state';
import { updateAsCellSummary } from './timeline-cell';
import { readTimelineJson, sendTimelineJson } from './timeline';

const textOf = (form: Element): HTMLTextAreaElement | null =>
  form.querySelector<HTMLTextAreaElement>('.as-timeline__text');
const typeOf = (form: Element): HTMLSelectElement | null =>
  form.querySelector<HTMLSelectElement>('.as-timeline__type');

/** 사진은 붙일 기록이 생긴 뒤에 올린다. */
async function uploadPicked(form: HTMLElement, orderId: string, logId: string | number | undefined): Promise<void> {
  const picked = dockFiles(form);
  if (!picked.length || !logId) return;
  const status = form.querySelector<HTMLElement>('.as-rchart-dock__status');
  await uploadAsLogFiles(orderId, logId, picked, status, { asKind: asKindOf(form) });
  const input = form.querySelector<HTMLInputElement>('.as-rchart-dock__file');
  if (input) input.value = '';
  const order = dockController(form);
  if (order) order.clear();
  else renderDockPreview(form);
}

/** 저장한 기록을 목록 맨 위에 바로 끼운다. 회차 차트에는 이 목록이 없다. */
function putOnTop(form: HTMLElement, html: string): void {
  const stream = form.parentElement?.querySelector<HTMLElement>('.as-timeline__stream');
  if (!stream) return;
  stream.insertAdjacentHTML('afterbegin', html);
  highlightTimelineStatic(stream);
  form.parentElement?.querySelector('.as-timeline__empty')?.remove();
}

async function saveNewLog(form: HTMLElement, orderId: string, textBox: HTMLTextAreaElement, text: string): Promise<void> {
  const type = typeOf(form);
  const chart = form.closest('.as-rchart');
  const data = await readTimelineJson(await sendTimelineJson(
    '/api/orders/' + encodeURIComponent(orderId) + '/as/log', 'POST', { type: type?.value || 'memo', text }));
  if (!data.success) throw new Error(data.message || '기록 추가 실패');
  await uploadPicked(form, orderId, data.entry?.id);
  const html = data.html ?? '';
  putOnTop(form, html);
  updateAsCellSummary(orderId, html, { line: 'recent', countDelta: 1 });
  textBox.value = '';
  if (chart) await refreshRoundChart(orderId);
  else if (type) type.value = 'memo';
}

/** 연달아 눌러 같은 기록이 두 번 남지 않게 막는다. 저장하지 못하면 적은 글을 그대로 둔다. */
async function submitQuickAdd(form: HTMLElement): Promise<void> {
  if (isBusy(form)) return;
  const orderId = orderIdOf(form);
  const textBox = textOf(form);
  const text = textBox?.value.trim();
  if (!orderId || !textBox || !text) return;
  const button = form.querySelector<HTMLButtonElement>('.as-timeline__submit');
  await whileBusy(form, button, () => saveNewLog(form, orderId, textBox, text), (error) => {
    window.alert(errorText(error) || '기록 추가 중 오류');
  });
}

const FORMS: [string, (form: HTMLFormElement) => unknown][] = [
  ['.as-timeline__quick-add', submitQuickAdd],
  ['.as-tl-item__edit-form', submitLogEdit],
  ['.as-billing-form', submitBillingDecision],
];

export function onChartSubmit(e: Event): void {
  for (const [selector, submit] of FORMS) {
    const form = closestOf<HTMLFormElement>(e, selector);
    if (!form) continue;
    e.preventDefault();
    submit(form);
    return;
  }
}

/** Ctrl(⌘)+Enter 로 저장한다. 한글을 조합하는 중의 Enter(229)는 저장으로 여기지 않는다. */
const isSaveKey = (e: KeyboardEvent): boolean =>
  (e.ctrlKey || e.metaKey) && e.key === 'Enter' && !e.isComposing && e.keyCode !== 229;

export function onChartKey(e: KeyboardEvent): void {
  const text = closestOf(e, '.as-timeline__text');
  if (!text || !isSaveKey(e)) return;
  e.preventDefault();
  const quickAdd = text.closest<HTMLElement>('.as-timeline__quick-add');
  if (quickAdd) void submitQuickAdd(quickAdd);
  else void submitLogEdit(text.closest<HTMLElement>('.as-tl-item__edit-form'));
}

/** 자주 쓰는 글을 넣어 주기만 한다. 적던 글이 있으면 그 뒤에 잇고, 저장은 사람이 누른다. */
export function onPreset(e: MouseEvent): void {
  const preset = closestOf(e, '.as-tl-preset');
  const form = preset?.closest('.as-timeline')?.querySelector('.as-timeline__quick-add');
  if (!preset || !form) return;
  const type = typeOf(form);
  if (type) type.value = preset.dataset.type || 'memo';
  const text = textOf(form);
  if (!text) return;
  const before = text.value.trim();
  text.value = (before ? before + ' ' : '') + (preset.dataset.text || '');
  text.focus();
}
