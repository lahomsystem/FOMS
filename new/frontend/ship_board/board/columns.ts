/** 표 머리의 가장자리를 끌어 칸 너비를 바꾸고 기억한다. */
import { stopWhenRemoved } from '../../shell/screen';
import { applyWidths, forgetWidths, rememberWidths, resizable, savedWidths } from './column-widths';

/** 휴대폰에서 이미지를 저장할 때 표를 늦게 받아 끼우고 알린다. */
const TABLE_LOADED = 'foms:ship-pc-table-loaded';

/** 이보다 좁은 화면에서는 너비를 바꾸지 않고, 기억한 너비도 쓰지 않는다. */
const NARROW = 992;
const isNarrow = (): boolean => window.innerWidth <= NARROW;

/** 이미 듣고 있는 표와 단추. 표를 늦게 끼웠다는 알림이 여러 번 와도 한 번만 건다. */
const wired = new WeakSet<Element>();

function wireOnce(element: Element | null, wire: () => void): void {
  if (!element || wired.has(element)) return;
  wired.add(element);
  wire();
}

/** 마우스를 떼면 그때의 너비를 기억한다. */
function drag(event: MouseEvent, table: HTMLElement): void {
  if (isNarrow()) return;
  event.preventDefault();
  event.stopPropagation();
  const head = (event.currentTarget as Element).closest('th');
  const found = resizable(table, head?.dataset.colKey ?? '');
  if (!found) return;
  const { col, column } = found;
  const from = event.clientX;
  const width = col.offsetWidth || column.usual;
  const move = ({ clientX }: MouseEvent): void => {
    col.style.width = `${Math.max(column.least, width + clientX - from)}px`;
  };
  const drop = (): void => {
    table.classList.remove('col-resizing');
    document.body.classList.remove('col-resizing-active');
    document.removeEventListener('mousemove', move);
    document.removeEventListener('mouseup', drop);
    rememberWidths(table);
  };
  table.classList.add('col-resizing');
  document.body.classList.add('col-resizing-active');
  document.addEventListener('mousemove', move);
  document.addEventListener('mouseup', drop);
}

function wireHandles(table: HTMLElement): void {
  for (const handle of table.querySelectorAll<HTMLElement>('thead th[data-col-key] .col-resize-handle')) {
    handle.addEventListener('mousedown', (event) => drag(event, table));
  }
}

function setUp(): void {
  const table = document.getElementById('shipment-dashboard-table');
  if (!table) return;
  applyWidths(table, isNarrow() ? {} : savedWidths());
  if (!isNarrow()) wireOnce(table, () => wireHandles(table));
  const reset = document.getElementById('btn-reset-column-widths');
  wireOnce(reset, () => reset?.addEventListener('click', () => {
    forgetWidths();
    applyWidths(table, {});
  }));
}

export function startColumns(root: HTMLElement): void {
  setUp();
  document.addEventListener(TABLE_LOADED, setUp);
  stopWhenRemoved(root, [() => document.removeEventListener(TABLE_LOADED, setUp)]);
}
