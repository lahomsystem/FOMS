/** 체크리스트 칸에서 적고 누르는 일. */
import { board, findRow, type Redraw, type Wizard } from './board';
import { fold } from './fold';
import { growToText } from './panel';
import { addRow, copyToOthers, MOST_ROWS, removeRow } from './rows';
import { stopWaiting, waitForSpot } from './tool';

const FULL = `한 시트에 ${MOST_ROWS}줄까지 적을 수 있습니다.`;

const newBox = (panel: HTMLElement): HTMLTextAreaElement | null => panel.querySelector('[data-ck-new]');

/** [추가] 칸에 적은 글을 줄로 만든다. */
function addWritten(panel: HTMLElement, wizard: Wizard, redraw: Redraw): void {
  const box = newBox(panel), sheet = wizard.sheet(), text = box?.value.trim();
  if (!box || !sheet || !text) return;
  if (!addRow(sheet, { id: wizard.rid('c-'), text })) { wizard.toast(FULL); return; }
  box.value = '';
  growToText(box);
  wizard.markDirty();
  redraw();
}

function copyRows(wizard: Wizard, redraw: Redraw): void {
  const sheet = wizard.sheet();
  if (!sheet) return;
  const { added, left } = copyToOthers(sheet, wizard.state().sheets, () => wizard.rid('c-'));
  const said = added ? '다른 시트에도 넣었습니다.' : '다른 시트에 이미 모두 들어 있습니다.';
  wizard.toast(left ? `${FULL} ${left}줄은 넣지 못했습니다.` : said);
  if (!added) return;
  wizard.markDirty();
  redraw();
}

function remove(wizard: Wizard, id: string, redraw: Redraw): void {
  const sheet = wizard.sheet();
  if (!sheet) return;
  removeRow(sheet, id);
  if (board.waiting === id) board.waiting = null;
  wizard.markDirty();
  redraw();
}

function onClick(event: Event, panel: HTMLElement, wizard: Wizard, redraw: Redraw): void {
  const target = event.target as HTMLElement;
  const { dataset } = target.closest<HTMLElement>('button, [data-ck-row]') ?? target;
  if ('ckFold' in dataset) fold(!board.isFolded, redraw);
  else if ('ckAdd' in dataset) { addWritten(panel, wizard, redraw); newBox(panel)?.focus(); }
  else if ('ckCopy' in dataset) copyRows(wizard, redraw);
  else if (dataset.ckRemove) remove(wizard, dataset.ckRemove, redraw);
  else if (dataset.ckPlace) { board.selected = dataset.ckPlace; waitForSpot(wizard, dataset.ckPlace, redraw); }
  else if (dataset.ckRow && dataset.ckRow !== board.selected && !target.closest('textarea')) { board.selected = dataset.ckRow; redraw(); }
}

function onInput(event: Event, wizard: Wizard, redraw: Redraw): void {
  const box = event.target as HTMLTextAreaElement;
  growToText(box);
  const row = findRow(wizard, box.dataset.ckText);
  if (!row) return;
  row.text = box.value;
  wizard.markDirty();
  // 한글을 조합하는 중에 칸을 새로 만들면 글자가 깨지므로 조합이 끝난 뒤에 그린다.
  if (!(event as InputEvent).isComposing) redraw();
}

/** 글을 다 지우고 떠난 줄은 없앤다. 남겨 두면 기사님 휴대폰의 번호와 어긋난다. */
function onLeave(event: FocusEvent, panel: HTMLElement, wizard: Wizard, redraw: Redraw): void {
  const box = event.target as HTMLTextAreaElement;
  // 다른 창으로 잠깐 옮긴 것이면 그대로 둔다. 다시 그리는 중에 떨어진 칸도 떠난 것이 아니다.
  if (!document.hasFocus() || !box.isConnected) return;
  if (box === newBox(panel)) { addWritten(panel, wizard, redraw); return; }
  const row = findRow(wizard, box.dataset.ckText);
  if (row && !row.text.trim()) window.setTimeout(() => { if (!row.text.trim()) remove(wizard, row.id, redraw); });
}

function onKey(event: KeyboardEvent, panel: HTMLElement, wizard: Wizard, redraw: Redraw): void {
  if (event.key !== 'Enter' || event.shiftKey || event.isComposing || !(event.target instanceof HTMLTextAreaElement)) return;
  event.preventDefault();
  if (event.target === newBox(panel)) addWritten(panel, wizard, redraw);
  else newBox(panel)?.focus();
}

export function listenToPanel(panel: HTMLElement, wizard: Wizard, redraw: Redraw): void {
  panel.addEventListener('click', (event) => onClick(event, panel, wizard, redraw));
  panel.addEventListener('input', (event) => onInput(event, wizard, redraw));
  panel.addEventListener('compositionend', () => redraw());
  panel.addEventListener('focusout', (event) => onLeave(event, panel, wizard, redraw));
  panel.addEventListener('keydown', (event) => onKey(event, panel, wizard, redraw));
  panel.addEventListener('focusin', (event) => {
    const id = (event.target as HTMLElement).dataset.ckText;
    if (!id || id === board.selected) return;
    board.selected = id;
    stopWaiting(redraw);
    redraw();
  });
}
