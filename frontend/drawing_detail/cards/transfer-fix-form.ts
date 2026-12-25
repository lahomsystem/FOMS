/**
 * 도면 전달 창의 칸을 읽고 고친다.
 *
 * 셸이 화면을 갈아 끼우면 창도 새로 오므로, 찾은 칸을 들고 있지 않고 쓸 때마다 찾는다.
 */

/** 올린 파일이 바꿀 도면을 고르는 칸(drawing_base). */
export type PicksMaker = NonNullable<Window['FomsFixPicks']>;

/** 지금 도면 한 장. */
type Current = ReturnType<Parameters<PicksMaker['create']>[0]['currents']>[number];

/** 작업실 상세가 심어 둔 주문 자료 가운데 여기서 보는 것. */
interface Config {
  order_id: number;
  drawing_status?: string;
  drawing_files?: (Current | null)[] | null;
}

const PENDING = '#dw-transfer-pending-cards .dw-pending-checkbox';

function byId<T extends HTMLElement>(id: string): T | null {
  return document.getElementById(id) as T | null;
}

export function config(): Partial<Config> {
  try {
    return (JSON.parse(byId('erp-drawing-workbench-config')?.textContent || '{}') || {}) as Config;
  } catch {
    return {};
  }
}

/** 이 주문의 지금 도면. key 가 없는 것은 바꿀 수 없으니 뺀다. */
export function currentDrawings(): Current[] {
  return (config().drawing_files ?? []).filter((file): file is Current => Boolean(file?.key));
}

export function transferModal(): HTMLElement | null {
  return byId('dwTransferModal');
}

/** 전달 창 안의 한 자리. */
export function inModal(selector: string): HTMLElement | null {
  return transferModal()?.querySelector<HTMLElement>(selector) ?? null;
}

/** '바뀐 도면' 줄. 생산 · 시공 단계에서만 그려져 있다. */
export function changedLine(): HTMLElement | null {
  return inModal('[data-dfx-changed]');
}

export function chosenFiles(): File[] {
  return Array.from(byId<HTMLInputElement>('dw-transfer-files')?.files ?? []);
}

function checkedValues(selector: string): string[] {
  return Array.from(document.querySelectorAll<HTMLInputElement>(`${selector}:checked`), ({ value }) => value);
}

/** 함께 보내려고 골라 둔 전달 대기 시트. */
export function chosenSheets(): string[] {
  return checkedValues(PENDING);
}

/** 바꾸려고 고른 지금 도면. */
export function chosenTargets(): string[] {
  return checkedValues('#dw-transfer-target-cards .drawing-target-checkbox');
}

/** 전달 모드 칸. 아직 고르지 않았으면 값이 빈 글이다. */
export function modeBox(): HTMLSelectElement | null {
  return byId<HTMLSelectElement>('dw-transfer-mode');
}

/** 전달 대기 시트를 이번 전달에서 뺀다. 손으로 푼 것처럼 알려 다른 칸도 따라 바뀌게 한다. */
export function uncheckSheet(sheetId: string | null | undefined): void {
  document.querySelectorAll<HTMLInputElement>(PENDING).forEach((box) => {
    if (box.value !== sheetId || !box.checked) return;
    box.checked = false;
    box.dispatchEvent(new Event('change', { bubbles: true }));
  });
}

/** '교체 대상 도면 선택' 칸을 보이거나 감춘다. 교체 모드에서만 손대고, 감추면 고른 것도 비운다. */
export function showTargets(isNeeded: boolean): void {
  const wrap = byId('dw-transfer-target-wrap');
  if (!wrap || modeBox()?.value.toUpperCase() !== 'REPLACE') return;
  wrap.style.display = isNeeded ? 'block' : 'none';
  if (isNeeded) return;
  document.querySelectorAll('#dw-transfer-target-cards .drawing-target-card').forEach((card) => {
    card.classList.remove('selected');
    const box = card.querySelector<HTMLInputElement>('.drawing-target-checkbox');
    if (box) box.checked = false;
  });
}

export function markNote(isMissing: boolean): void {
  const error = inModal('[data-dfx-note-error]');
  if (error) error.hidden = !isMissing;
  byId('dw-transfer-note')?.classList.toggle('dfx-note-invalid', isMissing);
}
