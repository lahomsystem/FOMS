/** 기록의 사진 차례를 바꾸고, 도면인지 사진인지 바꾸고, 크게 본다. */
import { closestOf } from './listen';
import { imageViewer } from './outside';
import { refreshRoundChart } from './round-chart';
import { errorText, showFeedback } from './state';
import { readTimelineJson, sendTimelineJson } from './timeline';

const WRAP = '.as-rchart-file-wrap';
const KIND_FAILED = '도면 표시를 바꾸지 못했습니다.';

/** 지금 끌고 있는 사진. 바깥에서 끌어온 파일과 가르는 데에도 쓴다. */
export let chartDragWrap: HTMLElement | null = null;

const wrapsIn = (row: Element) => Array.from(row.querySelectorAll<HTMLElement>(WRAP));

const orderUrl = (orderId: string) => `/api/orders/${encodeURIComponent(orderId)}/attachments`;

function renumber(row: Element): void {
  wrapsIn(row).forEach((wrap, index) => {
    const badge = wrap.querySelector('.as-attach-ord');
    if (badge) badge.textContent = String(index + 1);
  });
}

async function saveFileOrder(row: Element): Promise<void> {
  const orderId = row.closest<HTMLElement>('.as-rchart')?.dataset.orderId;
  const logId = row.closest<HTMLElement>('.as-tl-item')?.dataset.logId;
  const ids = wrapsIn(row).map((wrap) => Number(wrap.dataset.attachmentId)).filter((id) => Number.isFinite(id) && id > 0);
  if (!orderId || !logId || !ids.length) return;
  try {
    const data = await readTimelineJson(await sendTimelineJson(`${orderUrl(orderId)}/reorder`, 'POST', { as_log_id: logId, ids }));
    if (!data.success) throw new Error(data.message || '순서 저장 실패');
  } catch (error) {
    showFeedback(errorText(error) || '순서 저장 중 오류가 났습니다.', true);
    await refreshRoundChart(orderId);
  }
}

function showKind(flip: HTMLElement, wrap: Element, isDrawing: boolean): void {
  flip.setAttribute('aria-pressed', String(isDrawing));
  flip.classList.toggle('as-kind-flip--on', isDrawing);
  flip.title = isDrawing ? '도면입니다. 누르면 사진으로 바꿉니다' : '사진입니다. 누르면 도면으로 바꿉니다';
  const tag = wrap.querySelector('.foms-as-kind-tag');
  if (!isDrawing) {
    tag?.remove();
  } else if (!tag) {
    const added = document.createElement('span');
    added.className = 'foms-as-kind-tag foms-as-kind-tag--on-thumb';
    added.textContent = '도면';
    wrap.insertBefore(added, flip);
  }
}

/** 올린 그림을 사진과 도면 사이에서 바꾼다. 서버가 받은 뒤에만 표시를 바꾼다. */
export async function onKindFlip(e: MouseEvent): Promise<void> {
  const flip = closestOf<HTMLButtonElement>(e, '.as-kind-flip');
  if (!flip || flip.disabled) return;
  e.preventDefault();
  const wrap = flip.closest<HTMLElement>(WRAP);
  const orderId = flip.closest<HTMLElement>('.as-rchart')?.dataset.orderId;
  const attachmentId = wrap?.dataset.attachmentId;
  if (!wrap || !orderId || !attachmentId) return;
  const toDrawing = flip.getAttribute('aria-pressed') !== 'true';
  flip.disabled = true;
  try {
    const url = `${orderUrl(orderId)}/${encodeURIComponent(attachmentId)}`;
    const data = await readTimelineJson(await sendTimelineJson(url, 'PATCH', { as_kind: toDrawing ? 'drawing' : null }));
    if (!data.success) throw new Error(data.error || data.message || KIND_FAILED);
    showKind(flip, wrap, toDrawing);
  } catch (error) {
    showFeedback(errorText(error) || KIND_FAILED, true);
  } finally {
    flip.disabled = false;
  }
}

export function onNudge(e: MouseEvent): void {
  const nudge = closestOf(e, '.as-attach-nudge');
  if (!nudge) return;
  e.preventDefault();
  const wrap = nudge.closest(WRAP);
  const row = nudge.closest('.as-rchart-row__files');
  if (!wrap || !row) return;
  const step = Number(nudge.getAttribute('data-dir'));
  const beside = step < 0 ? wrap.previousElementSibling : step > 0 ? wrap.nextElementSibling : null;
  if (!beside) return;
  if (step < 0) row.insertBefore(wrap, beside);
  else row.insertBefore(beside, wrap);
  renumber(row);
  void saveFileOrder(row);
}

export function onOrderDragStart(e: DragEvent): void {
  const wrap = closestOf(e, `${WRAP}[draggable="true"]`);
  if (!wrap) return;
  chartDragWrap = wrap;
  if (e.dataTransfer) e.dataTransfer.effectAllowed = 'move';
}

export function onOrderDragOver(e: DragEvent): void {
  if (chartDragWrap && closestOf(e, '.as-rchart-row__files')?.contains(chartDragWrap)) e.preventDefault();
}

export function onOrderDrop(e: DragEvent): void {
  const wrap = closestOf(e, WRAP);
  const row = wrap?.closest('.as-rchart-row__files');
  const dragged = chartDragWrap;
  if (!wrap || !dragged || wrap === dragged || !row?.contains(dragged)) return;
  e.preventDefault();
  const wraps = wrapsIn(row);
  const goesAfter = wraps.indexOf(dragged) < wraps.indexOf(wrap);
  row.insertBefore(dragged, goesAfter ? wrap.nextSibling : wrap);
  chartDragWrap = null;
  renumber(row);
  void saveFileOrder(row);
}

export function onOrderDragEnd(): void {
  chartDragWrap = null;
}

/** 기록에 붙은 파일을 누르면 그림은 크게 보여 주고, 그 밖의 파일은 새 창으로 연다. */
export function onFileOpen(e: MouseEvent): void {
  const button = closestOf(e, '.as-rchart-file');
  if (!button) return;
  const row = button.closest('.as-rchart-row__files');
  const images = (row ? Array.from(row.querySelectorAll<HTMLElement>('.as-rchart-file')) : [button])
    .filter((file) => file.dataset.fileImage === '1');
  const index = images.indexOf(button);
  const viewer = imageViewer();
  if (viewer && index >= 0) {
    viewer.open(images.map((image) => ({ url: image.dataset.fileUrl, name: image.dataset.fileName, type: 'image' })), index);
  } else if (button.dataset.fileUrl) {
    window.open(button.dataset.fileUrl, '_blank', 'noopener');
  }
}
