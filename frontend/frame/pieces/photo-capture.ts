/**
 * 폰에서 사진 찍기. 사진을 받는 파일 칸은 뒤 카메라로 열고, `[data-foms-photo-capture]` 묶음의 카메라 · 갤러리 단추를 잇는다.
 * 주문 마법사도 쓰므로 `window.FOMSPhotoCapture` 를 내놓는다.
 */

import { ask, offer } from '../../shell/hub';

type Scope = (Document | HTMLElement) & { _fomsPhotoCaptureObserver?: MutationObserver };
type Marked = HTMLElement & { _fomsPhotoCaptureBound?: boolean; _fomsPhotoCaptureFocusBound?: boolean };

const GALLERY = 'foms-photo-capture__gallery-input';
const NOT_CAMERA = ['.pdf', '.zip', '.dwg', '.doc', '.docx', '.xlsx'];

function shouldUseEnvironmentCapture(input: HTMLInputElement): boolean {
  if (!input || input.type !== 'file') return false;
  const accept = String(input.getAttribute('accept') || '').toLowerCase();
  if (!accept.includes('image')) return false;
  if (input.hasAttribute('capture')) return false;
  // 아이폰에서 카메라만 열리지 않고 갤러리도 고를 수 있어야 하는 칸은 이 표시를 달아 뺀다.
  if (input.hasAttribute('data-foms-no-capture')) return false;
  if (input.classList.contains(GALLERY)) return false;
  return !NOT_CAMERA.some((ext) => accept.includes(ext));
}

function applyEnvironmentCapture(root?: ParentNode | null): void {
  const scope = root && (root as Partial<ParentNode>).querySelectorAll ? root : document;
  scope.querySelectorAll<HTMLInputElement>('input[type="file"]').forEach((input) => {
    if (shouldUseEnvironmentCapture(input)) input.setAttribute('capture', 'environment');
  });
}

function isCoarsePointer(): boolean {
  try {
    return !!(window.matchMedia && window.matchMedia('(pointer: coarse)').matches);
  } catch {
    return false;
  }
}

/** 붙여 넣기는 PC 에서만 되므로 손가락으로 쓰는 기기에서는 숨긴다. */
function showDesktopPasteControls(widget: Element): void {
  const coarse = isCoarsePointer();
  widget.querySelectorAll('[data-show-on="desktop"]').forEach((el) => { el.classList.toggle('d-none', coarse); });
  widget.querySelector('[data-erp-attachment-paste-zone]')?.classList.toggle('d-none', coarse);
}

/** 갤러리에서 고른 파일을 AS 접수가 받으면 거기에, 아니면 원래 파일 칸에 넣는다. */
function handOver(galleryInput: HTMLInputElement, targetInput: HTMLInputElement | null): void {
  if (!galleryInput.files || !galleryInput.files.length) return;
  const selected = Array.from(galleryInput.files);
  const appendAsReceive = ask<(files: File[]) => void>('erpAppendAsReceiveFiles');
  if (typeof appendAsReceive === 'function') {
    appendAsReceive(selected);
  } else if (targetInput) {
    targetInput.files = galleryInput.files;
    targetInput.dispatchEvent(new Event('change', { bubbles: true }));
  }
  galleryInput.value = '';
}

function bindPhotoCaptureWidget(widget: Marked): void {
  if (!widget || widget._fomsPhotoCaptureBound) return;
  widget._fomsPhotoCaptureBound = true;

  const targetId = widget.getAttribute('data-target-input');
  const targetInput = (targetId
    ? document.getElementById(targetId)
    : widget.querySelector(`input[type="file"]:not(.${GALLERY})`)) as HTMLInputElement | null;

  const cameraBtn = widget.querySelector('[data-action="camera"]');
  if (cameraBtn && targetInput) cameraBtn.addEventListener('click', () => { targetInput.click(); });

  const galleryInput = widget.querySelector<HTMLInputElement>(`input.${GALLERY}`);
  const galleryBtn = widget.querySelector('[data-action="gallery"]');
  if (galleryBtn && galleryInput) {
    galleryBtn.addEventListener('click', () => { galleryInput.click(); });
    galleryInput.addEventListener('change', () => { handOver(galleryInput, targetInput); });
  }

  showDesktopPasteControls(widget);
}

function bindPhotoCaptureWidgets(root: ParentNode): void {
  const scope = root && (root as Partial<ParentNode>).querySelectorAll ? root : document;
  scope.querySelectorAll<HTMLElement>('[data-foms-photo-capture]').forEach(bindPhotoCaptureWidget);
}

function initAsReceiveModalFocus(): void {
  const modal = document.getElementById('asReceiveModal') as Marked | null;
  if (!modal || modal._fomsPhotoCaptureFocusBound) return;
  modal._fomsPhotoCaptureFocusBound = true;
  modal.addEventListener('shown.bs.modal', () => {
    if (!isCoarsePointer()) return;
    const cameraBtn = modal.querySelector<HTMLElement>('[data-action="camera"]');
    if (cameraBtn && typeof cameraBtn.focus === 'function') cameraBtn.focus();
  });
}

/** 나중에 붙는 칸에도 똑같이 건다. */
function watchNewFields(scope: Scope): void {
  if (scope._fomsPhotoCaptureObserver) return;
  const observer = new MutationObserver((mutations) => {
    mutations.forEach((mutation) => {
      mutation.addedNodes.forEach((node) => {
        if (!node || node.nodeType !== 1) return;
        applyEnvironmentCapture(node as HTMLElement);
        bindPhotoCaptureWidgets(node as HTMLElement);
      });
    });
  });
  observer.observe(scope, { childList: true, subtree: true });
  scope._fomsPhotoCaptureObserver = observer;
}

function initPhotoCapture(root?: HTMLElement | Document | null): void {
  const scope: Scope = root && root.nodeType === 1 ? root : document;
  applyEnvironmentCapture(scope);
  bindPhotoCaptureWidgets(scope);
  initAsReceiveModalFocus();
  watchNewFields(scope);
}

offer('FOMSPhotoCapture', { applyEnvironmentCapture, initPhotoCapture, isCoarsePointer }, { forOldScripts: true });

if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', () => { initPhotoCapture(document); });
else initPhotoCapture(document);
