/** 이미 적은 기록에 사진을 더 붙인다. */
import { html, setHtml } from '../shell/html';

import { uploadAsLogFiles } from './chart-upload';
import { fileOrderIn } from './file-order';
import { closestOf } from './listen';
import { asKindOf, type FileOrder } from './outside';
import { refreshRoundChart } from './round-chart';

const STAGE = html`
  <div class="as-rchart-row__stage-preview as-attach-order"></div>
  <div class="foms-as-kind" role="group" aria-label="올리는 것">
    <button type="button" data-as-kind="" aria-pressed="true">사진</button>
    <button type="button" data-as-kind="drawing" aria-pressed="false">도면</button>
  </div>
  <div class="as-rchart-row__stage-actions">
    <button type="button" class="btn btn-sm btn-outline-secondary as-rchart-row__stage-pick"><i class="fas fa-paperclip" aria-hidden="true"></i> 파일</button>
    <span class="as-rchart-row__stage-hint">캡처는 Ctrl+V · 파일은 끌어다 놓기</span>
    <button type="button" class="btn btn-sm btn-primary as-rchart-row__stage-send">올리기</button>
    <button type="button" class="btn btn-sm btn-link as-rchart-row__stage-cancel">취소</button>
  </div>`;

const stageOf = (item: Element | null) => item?.querySelector<HTMLElement>('.as-rchart-row__stage') ?? null;

const stageOrder = (stage: Element | null): FileOrder | null => fileOrderIn(stage, '.as-rchart-row__stage-preview');

const orderIdAround = (element: Element) => element.closest<HTMLElement>('.as-rchart')?.dataset.orderId;

/** 기록 줄의 올리기 칸. 없으면 만든다. */
export function ensureRowStage(item: HTMLElement): HTMLElement {
  let stage = stageOf(item);
  if (!stage) {
    stage = document.createElement('div');
    stage.className = 'as-rchart-row__stage';
    // 붙여넣기는 포커스가 있는 곳에서 일어나므로 이 칸이 포커스를 받을 수 있어야 한다.
    stage.setAttribute('tabindex', '-1');
    setHtml(stage, STAGE);
    (item.querySelector('.as-rchart-row__text') ?? item).appendChild(stage);
  }
  stageOrder(stage);
  return stage;
}

function clearRowStage(item: Element | null): void {
  const stage = stageOf(item);
  if (!stage) return;
  stageOrder(stage)?.clear();
  stage.remove();
}

/** 올리기 칸에 파일을 담는다. 차례를 정하는 도구가 없으면 바로 올린다. */
export function stageAddFiles(item: HTMLElement | null, files: File[]): void {
  if (!item || !files.length) return;
  const logId = item.dataset.logId;
  const orderId = orderIdAround(item);
  if (!logId || !orderId) return;
  const stage = ensureRowStage(item);
  const order = stageOrder(stage);
  if (order) {
    order.addFiles(files);
    return;
  }
  void uploadAsLogFiles(orderId, logId, files, null, { asKind: asKindOf(stage) }).then(() => refreshRoundChart(orderId));
}

function openFilePicker(item: HTMLElement): void {
  const picker = document.createElement('input');
  picker.type = 'file';
  picker.multiple = true;
  picker.accept = 'image/*,video/*,.pdf,.doc,.docx';
  picker.addEventListener('change', () => stageAddFiles(item, Array.from(picker.files ?? [])));
  picker.click();
}

/** 기록 줄의 클립 단추. 붙여넣기 · 끌어다 놓기 · 파일 고르기를 함께 받는 칸을 연다. */
export function onRowAttach(e: MouseEvent): void {
  const attach = closestOf(e, '.as-tl-item__attach');
  const item = attach?.closest<HTMLElement>('.as-tl-item');
  if (!item?.dataset.logId || !orderIdAround(item)) return;
  ensureRowStage(item).focus({ preventScroll: true });
}

export function onStagePick(e: MouseEvent): void {
  const item = closestOf(e, '.as-rchart-row__stage-pick')?.closest<HTMLElement>('.as-tl-item');
  if (item) openFilePicker(item);
}

export function onStageSend(e: MouseEvent): void {
  const send = closestOf<HTMLButtonElement>(e, '.as-rchart-row__stage-send');
  const cancel = closestOf(e, '.as-rchart-row__stage-cancel');
  const item = (send ?? cancel)?.closest<HTMLElement>('.as-tl-item') ?? null;
  if (cancel) clearRowStage(item);
  else if (send && item) sendStage(send, item);
}

function sendStage(send: HTMLButtonElement, item: HTMLElement): void {
  const stage = stageOf(item);
  const files = stageOrder(stage)?.getFiles() ?? [];
  const logId = item.dataset.logId;
  const orderId = orderIdAround(item);
  if (!files.length || !logId || !orderId) {
    clearRowStage(item);
    return;
  }
  const baseSort = item.querySelectorAll('.as-rchart-file-wrap').length;
  send.disabled = true;
  void uploadAsLogFiles(orderId, logId, files, null, { baseSort, asKind: asKindOf(stage) })
    .then(() => refreshRoundChart(orderId))
    .finally(() => { send.disabled = false; });
}
