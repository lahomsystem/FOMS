/** 고칠 도면을 고르는 카드. */
import { ask } from '../../shell/hub';
import { drawingCurrentFilesByOrder } from './attachment-list';
import { escapeHtml } from './core';
import { currentRevisionOrderId } from './drawing';
import { gatewaySmallUrl } from './gateway';
import type { DrawingFile, ImageViewer, OrderId } from './types';

export function getDrawingCurrentFiles(orderId: OrderId): DrawingFile[] {
  const list = drawingCurrentFilesByOrder[orderId];
  return Array.isArray(list) ? list : [];
}

const keyOf = (f: DrawingFile): string => String(f?.key || '');
const viewUrlOf = (f: DrawingFile): string => String(f?.view_url || (f?.key ? `/api/files/view/${f.key}` : ''));
const nameOf = (f: DrawingFile, index: number): string => String(f?.filename || `도면 ${index + 1}`);

/** 사람이 세는 번호로 1부터 준다. 없으면 null 이다. */
export function getDrawingTargetNumber(orderId: OrderId, key: string | null | undefined): number | null {
  if (!key) return null;
  const idx = getDrawingCurrentFiles(orderId).findIndex((f) => keyOf(f) === String(key));
  return idx >= 0 ? (idx + 1) : null;
}

function isDrawingImageFile(f: DrawingFile): boolean {
  const probe = String(f?.filename || f?.key || '').toLowerCase();
  return /\.(jpg|jpeg|png|gif|webp|bmp|svg|heic|heif)(\?|$)/.test(probe);
}

const storageKeyAttribute = (key: string): string => (key ? ` data-storage-key="${escapeHtml(key)}"` : '');

/** 그림 주소를 저장소에서 바로 받는 주소로 바꿔 빨리 뜨게 한다. */
function loadPicturesFast(box: Element): void {
  ask<(box: Element) => void>('erpReplaceThumbnailsWithPresigned')?.(box);
}

function showPreviewOn(stage: Element, f: DrawingFile, filename: string): void {
  const viewUrl = viewUrlOf(f);
  if (!viewUrl) {
    stage.innerHTML = '<div class="text-muted small py-4 text-center">미리보기를 사용할 수 없습니다.</div>';
  } else if (isDrawingImageFile(f)) {
    stage.innerHTML = `<img src="${escapeHtml(viewUrl)}" alt="${escapeHtml(filename)}"${storageKeyAttribute(keyOf(f))}>`;
    loadPicturesFast(stage);
  } else {
    stage.innerHTML = `<div class="text-center py-4"><i class="fas fa-file-alt fa-3x text-secondary mb-2"></i><div class="small text-muted">${escapeHtml(filename)}</div><a class="btn btn-sm btn-outline-primary mt-2" href="${escapeHtml(viewUrl)}" target="_blank" rel="noopener">파일 열기</a></div>`;
  }
}

/** 고른 도면을 크게 보인다. 고른 것이 목록에 없으면 첫 도면을 보인다. */
function updateDrawingRevisionPreview(orderId: OrderId, key: string): void {
  const stage = document.getElementById('drawing-revision-preview-stage');
  const label = document.getElementById('drawing-revision-preview-label');
  const expandBtn = document.querySelector<HTMLButtonElement>('#drawing-revision-preview-expand');
  if (!stage) return;
  const files = getDrawingCurrentFiles(orderId);
  if (!files.length) {
    stage.innerHTML = '<div class="text-muted small py-4 text-center">전달된 도면이 없습니다.</div>';
    if (label) label.textContent = '';
    if (expandBtn) expandBtn.disabled = true;
    return;
  }
  const index = Math.max(0, files.findIndex((f) => keyOf(f) === key));
  const f = files[index] ?? null;
  const filename = nameOf(f, index);
  showPreviewOn(stage, f, filename);
  if (label) label.textContent = `${index + 1}번 · ${filename}`;
  if (expandBtn) {
    expandBtn.disabled = !(viewUrlOf(f) && isDrawingImageFile(f));
    expandBtn.dataset.focusKey = keyOf(f);
  }
}

export function openDrawingRevisionViewer(orderId: OrderId, focusKey: string): void {
  const viewer = ask<ImageViewer>('GlobalImageViewer');
  if (!viewer) return;
  const files = getDrawingCurrentFiles(orderId)
    .filter(isDrawingImageFile)
    .map((f) => ({
      view_url: viewUrlOf(f),
      download_url: String(f?.download_url || viewUrlOf(f)),
      filename: String(f?.filename || '도면'),
      key: keyOf(f),
    }))
    .filter((f) => !!f.view_url);
  if (!files.length) return;
  viewer.open(files, Math.max(0, files.findIndex((f) => f.key === focusKey)));
}

/** 카드에는 중간 크기 그림을 쓴다. 그런 그림이 없으면 원래 그림을 쓰고, 불러오다 실패해도 원래 그림으로 한 번 되돌린다. */
function thumbHtml(f: DrawingFile, filename: string): string {
  if (!isDrawingImageFile(f)) return `<i class="fas fa-file-alt text-secondary"></i>`;
  const viewUrl = viewUrlOf(f);
  const midUrl = gatewaySmallUrl(keyOf(f), 640);
  return `<img src="${escapeHtml(midUrl || viewUrl)}" data-full-src="${escapeHtml(viewUrl)}" alt="${escapeHtml(filename)}"${storageKeyAttribute(keyOf(f))} onerror="this.onerror=null;if(this.dataset.fullSrc)this.src=this.dataset.fullSrc;">`;
}

function buildDrawingTargetCards(orderId: OrderId, selected: string, role: string): string {
  return getDrawingCurrentFiles(orderId).map((f, idx) => {
    const key = keyOf(f);
    const filename = nameOf(f, idx);
    const activeCls = key === selected ? 'is-active' : '';
    const selectedBadge = key === selected ? '<span class="drawing-target-selected-pill">선택됨</span>' : '';
    return `
              <button type="button"
                class="drawing-target-card ${activeCls}"
                data-role="${escapeHtml(role)}"
                data-key="${encodeURIComponent(key)}">
                <div class="drawing-target-card-thumb">${selectedBadge}${thumbHtml(f, filename)}</div>
                <div class="drawing-target-card-meta">
                  <span class="num">${idx + 1}번</span><br />
                  <span title="${escapeHtml(filename)}">${escapeHtml(filename)}</span>
                </div>
              </button>
            `;
  }).join('');
}

function syncDrawingTargetCardSelection(role: string, selectedKey: string): void {
  document.querySelectorAll(`.drawing-target-card[data-role="${role}"]`).forEach((el) => {
    const key = decodeURIComponent(el.getAttribute('data-key') || '');
    el.classList.toggle('is-active', key === selectedKey);
  });
}

export function selectDrawingTargetByCard(role: string, key: string | null | undefined): void {
  if (role !== 'revision') return;
  const selectedKey = String(key || '');
  const selectEl = document.querySelector<HTMLSelectElement>('#drawing-revision-target-key');
  if (selectEl) selectEl.value = selectedKey;
  syncDrawingTargetCardSelection('revision', selectedKey);
  if (currentRevisionOrderId) updateDrawingRevisionPreview(currentRevisionOrderId, selectedKey);
}

function helpText(count: number): string {
  if (count > 1) return '여러 장입니다. 수정 요청할 도면 번호를 선택해주세요.';
  return count === 1 ? '현재 1장입니다. 자동 선택되었습니다.' : '현재 전달된 도면이 없습니다.';
}

function optionsHtml(files: DrawingFile[]): string {
  const options = files.map((f, idx) => `<option value="${escapeHtml(keyOf(f))}">${idx + 1}번 · ${escapeHtml(nameOf(f, idx))}</option>`);
  return ['<option value="">도면 선택</option>', ...options].join('');
}

/** 도면 수정 요청 창에 전달된 도면을 카드로 늘어놓는다. 한 장뿐이면 미리 골라 둔다. */
export function renderRevisionTargetSelector(orderId: OrderId): void {
  const cardsEl = document.getElementById('drawing-revision-target-cards');
  const selectEl = document.querySelector<HTMLSelectElement>('#drawing-revision-target-key');
  const helpEl = document.getElementById('drawing-revision-target-help');
  if (!selectEl || !cardsEl) return;
  const files = getDrawingCurrentFiles(orderId);
  selectEl.innerHTML = optionsHtml(files);
  if (files.length === 1) selectEl.value = keyOf(files[0] ?? null);
  cardsEl.innerHTML = buildDrawingTargetCards(orderId, selectEl.value, 'revision');
  loadPicturesFast(cardsEl);
  const showPicked = (): void => {
    syncDrawingTargetCardSelection('revision', selectEl.value);
    updateDrawingRevisionPreview(orderId, selectEl.value);
  };
  showPicked();
  selectEl.onchange = showPicked;
  if (helpEl) helpEl.textContent = helpText(files.length);
}
