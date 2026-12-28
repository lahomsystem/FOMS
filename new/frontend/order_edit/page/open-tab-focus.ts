/** 주문 탭을 연 뒤 담당자 칸 · 첨부 · AS 도면으로 내려가 눈에 띄게 한다. */
import { ask } from '../../shell/hub';

interface Panel { show(): void }
interface PanelType { getOrCreateInstance(element: Element, options?: { toggle: boolean }): Panel }
export interface Bootstrap { Tab: PanelType; Collapse: PanelType }

const CATEGORIES = ['measurement', 'drawing', 'construction', 'as'];
const AS_DRAWING_TRIES = 30;

function collapses(): PanelType | undefined {
  return ask<Partial<Bootstrap>>('bootstrap')?.Collapse;
}

function pulse(target: HTMLElement): void {
  if (typeof target.animate !== 'function') return;
  target.animate([
    { boxShadow: '0 0 0 0 rgba(13,110,253,0.0)' },
    { boxShadow: '0 0 0 6px rgba(13,110,253,0.40)' },
    { boxShadow: '0 0 0 0 rgba(13,110,253,0.0)' },
  ], { duration: 900, iterations: 2, easing: 'ease-out' });
}

/** 휴대폰에서는 담당자 칸이 접힌 자리 안에 있어 먼저 편다. */
function goToAssignee(): void {
  const target = document.getElementById('erp-manager-entry') || document.getElementById('erp-manager');
  if (!target) return;
  const folded = target.closest('.collapse:not(.show)');
  if (folded) {
    try {
      collapses()?.getOrCreateInstance(folded).show();
    } catch { /* 펴지 못해도 칸으로는 데려간다 */ }
  }
  setTimeout(() => {
    target.scrollIntoView({ behavior: 'smooth', block: 'center' });
    target.focus({ preventScroll: true });
    pulse(target);
  }, 280);
}

export function focusAssignee(button: HTMLElement): void {
  let done = false;
  const once = (): void => {
    if (done) return;
    done = true;
    goToAssignee();
  };
  button.addEventListener('shown.bs.tab', () => setTimeout(once, 200), { once: true });
  // 탭이 처음부터 열려 있으면 열렸다는 알림이 오지 않는다.
  setTimeout(() => {
    const pane = document.getElementById('erp-order')?.classList;
    if (pane?.contains('active') || pane?.contains('show')) once();
  }, 650);
}

function goToAttachments(category: string): void {
  const select = document.querySelector<HTMLSelectElement>('#erp-attachments-category');
  if (select && CATEGORIES.includes(category)) select.value = category;
  const target = document.getElementById('erp-attachments-gallery') || select
    || document.getElementById('erp-attachments-input') || document.getElementById('erp-attachments-status');
  if (!target) return;
  target.scrollIntoView({ behavior: 'smooth', block: 'center' });
  const { outline, outlineOffset } = target.style;
  target.style.outline = '3px solid rgba(13,110,253,0.5)';
  target.style.outlineOffset = '4px';
  setTimeout(() => {
    target.style.outline = outline;
    target.style.outlineOffset = outlineOffset;
  }, 1400);
}

export function focusAttachments(button: HTMLElement, category: string): void {
  button.addEventListener('shown.bs.tab', () => setTimeout(() => goToAttachments(category), 350), { once: true });
}

/** AS 도면 묶음은 불러올 때까지 숨어 있어 보일 때까지 기다린다. 휴대폰에서는 접힌 칸 안에 있어 먼저 편다. */
export function focusAsDrawing(): void {
  let tries = 0;
  const look = (): void => {
    const panel = document.getElementById('erp-as-drawing-panel');
    if (!panel || panel.classList.contains('d-none')) {
      tries += 1;
      if (tries < AS_DRAWING_TRIES) setTimeout(look, 200);
      return;
    }
    const fold = panel.closest('.collapse');
    const folds = collapses();
    if (fold && folds && !fold.classList.contains('show')) {
      fold.addEventListener('shown.bs.collapse', look, { once: true });
      folds.getOrCreateInstance(fold, { toggle: false }).show();
      return;
    }
    panel.scrollIntoView({ behavior: 'smooth', block: 'center' });
    panel.classList.add('is-notif-focus');
  };
  look();
}
