/** 시공일이 바뀐 주문의 줄을 찾아가 깜빡인다. */
import { ask, offer } from '../../shell/hub';
import { focusRemake, markRow } from '../board/focus-mark';

const FLASH_CLASS = 'erp-ship-change-flash';
const FLASH_MS = 1800;
/** 셸이 화면을 갈아 끼우면 스크롤이 처음으로 돌아가므로 그 뒤에 찾아간다. */
const SETTLE_MS = 400;
const JUMPED = 'shipmentAlertJumped';

let flashTimer: number | undefined;

const prefersReducedMotion = (): boolean => window.matchMedia('(prefers-reduced-motion: reduce)').matches;

function scrollToRow(row: Element): void {
  row.scrollIntoView({ behavior: prefersReducedMotion() ? 'auto' : 'smooth', block: 'center' });
}

function flashRow(row: HTMLElement): void {
  for (const flashing of document.querySelectorAll(`.${FLASH_CLASS}`)) flashing.classList.remove(FLASH_CLASS);
  // 너비를 재면 브라우저가 화면을 다시 그려, 같은 줄이어도 깜빡임이 처음부터 나온다.
  void row.offsetWidth;
  row.classList.add(FLASH_CLASS);
  window.clearTimeout(flashTimer);
  flashTimer = window.setTimeout(() => row.classList.remove(FLASH_CLASS), FLASH_MS);
}

function rowFromChip(chip: Element): HTMLElement | null {
  const href = chip.getAttribute('href') ?? '';
  return href.startsWith('#') ? document.getElementById(href.slice(1)) : null;
}

/** 알림 띠의 주문을 누르면 그 줄로 간다. */
export function onChipClick(event: Event, chip: Element): void {
  const row = rowFromChip(chip);
  if (!row) return;
  event.preventDefault();
  if (window.location.hash !== `#${row.id}`) window.location.hash = row.id;
  scrollToRow(row);
  if (!prefersReducedMotion()) flashRow(row);
}

/** 주소 끝의 `#줄이름` 이 출고 표의 줄이면 깜빡인다. */
function flashHashTarget(): void {
  const { hash } = window.location;
  if (hash.length < 2 || prefersReducedMotion()) return;
  const row = document.getElementById(hash.slice(1));
  if (row?.closest('#shipment-dashboard-table, #foms-tablet-ship-grid')) flashRow(row);
}

/** 화면에 보이는 그 주문의 줄. 휴대폰에는 같은 주문이 여러 날에 있을 수 있어 `date` 와 같은 날을 먼저 고른다. */
function shownRow(id: string, date: string): HTMLElement | undefined {
  const rows = document.querySelectorAll<HTMLElement>([
    `#shipment-dashboard-table tr[data-order-id="${id}"]`,
    `#foms-tablet-ship-grid tr[data-order-id="${id}"]`,
    `[data-ship-ph-row="${id}"]`,
    `.erp-shipment-mobile-v2 article.queue-card[data-order-id="${id}"]`,
  ].join(', '));
  const shown = [...rows].filter((row) => row.getClientRects().length > 0);
  const sameDay = date ? shown.find((row) => row.getAttribute('data-ship-ph-sheet')?.includes(`date=${date}`)) : undefined;
  return sameDay ?? shown[0];
}

/** 알림이 주소에 적어 둔 `focus_order` 주문의 줄로 간다. 거르기 때문에 화면에 없으면 가만히 있는다. */
function focusOrderRow(): void {
  const params = new URLSearchParams(window.location.search);
  const id = (params.get('focus_order') ?? '').replace(/\D/g, '');
  if (!id) return;
  if (params.get('remake') === '1' && focusRemake(id)) return;
  const row = shownRow(id, params.get('date') ?? '');
  if (!row) return;
  scrollToRow(row);
  flashRow(row);
  markRow(row);
}

/** 주소가 가리키는 주문으로 간다. 이 탭에서 출고 화면을 처음 열었을 때만 한다. */
export function jumpToAddressed(): void {
  if (ask(JUMPED)) return;
  offer(JUMPED, true);
  flashHashTarget();
  window.setTimeout(focusOrderRow, SETTLE_MS);
}
