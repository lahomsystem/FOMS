/** 길게 적힌 옵션과 비고를 한 줄씩, 또는 한꺼번에 펼치고 접는다. */

interface Kind {
  cell: string;
  button: string;
  summary: string;
  full: string;
  all: string;
  /** 접혀 있을 때와 펼쳤을 때의 그림 이름. */
  closedIcon: string;
  openIcon: string;
  /** 줄인 글을 다시 보일 때의 display. */
  summaryDisplay: string;
}

const OPTIONS: Kind = {
  cell: '.options-cell', button: '.toggle-options', summary: '.options-summary', full: '.options-full-content',
  all: '#toggle-all-options', closedIcon: 'fa-plus', openIcon: 'fa-minus', summaryDisplay: 'inline',
};
const NOTES: Kind = {
  cell: '.notes-cell', button: '.toggle-notes', summary: '.notes-summary', full: '.notes-full-content',
  all: '#toggle-all-notes', closedIcon: 'fa-chevron-down', openIcon: 'fa-chevron-up', summaryDisplay: 'block',
};

const isShown = (element: HTMLElement | null): boolean => element !== null && window.getComputedStyle(element).display !== 'none';

function toggleDisplay(element: HTMLElement | null, shown: string): void {
  if (element) element.style.display = isShown(element) ? 'none' : shown;
}

function flipIcon(button: Element, { closedIcon, openIcon }: Kind): void {
  const icon = button.querySelector('i');
  icon?.classList.toggle(closedIcon);
  icon?.classList.toggle(openIcon);
}

function setIcon(button: Element, { closedIcon, openIcon }: Kind, open: boolean): void {
  const icon = button.querySelector('i');
  icon?.classList.toggle(closedIcon, !open);
  icon?.classList.toggle(openIcon, open);
}

/** 모두 펼치기 단추의 그림을 지금 펼쳐진 줄 수에 맞춘다. */
function updateAllButton(kind: Kind): void {
  const all = document.querySelector(kind.all);
  const buttons = document.querySelectorAll(kind.button).length;
  if (!all || buttons === 0) return;
  const open = Array.from(document.querySelectorAll<HTMLElement>(kind.full)).filter(isShown).length === buttons;
  setIcon(all, kind, open);
  all.setAttribute('aria-expanded', String(open));
}

function toggleOne(event: Event, kind: Kind): void {
  const button = event.target instanceof Element ? event.target.closest(kind.button) : null;
  if (!button) return;
  event.preventDefault();
  event.stopPropagation();
  const cell = button.closest(kind.cell);
  if (!cell) return;
  const full = cell.querySelector<HTMLElement>(kind.full);
  toggleDisplay(cell.querySelector<HTMLElement>(kind.summary), kind.summaryDisplay);
  toggleDisplay(full, 'block');
  const open = isShown(full);
  cell.classList.toggle('expanded', open);
  flipIcon(button, kind);
  button.setAttribute('aria-expanded', String(open));
  updateAllButton(kind);
}

function setCell(cell: Element, kind: Kind, open: boolean): void {
  const button = cell.querySelector(kind.button);
  const summary = cell.querySelector<HTMLElement>(kind.summary);
  const full = cell.querySelector<HTMLElement>(kind.full);
  if (!button || isShown(full) === open) return;
  if (summary) summary.style.display = open ? 'none' : '';
  if (full) full.style.display = open ? 'block' : 'none';
  cell.classList.toggle('expanded', open);
  setIcon(button, kind, open);
  button.setAttribute('aria-expanded', String(open));
}

/** 단추의 그림을 보고 모두 펼치거나 접는다. 펼쳤으면 true. */
function toggleAll(button: Element, kind: Kind): boolean {
  const open = button.querySelector('i')?.classList.contains(kind.closedIcon) ?? false;
  flipIcon(button, kind);
  document.querySelectorAll(kind.cell).forEach((cell) => setCell(cell, kind, open));
  return open;
}

/** 문서에 거는 듣기. 탭에서 한 번만 부른다. */
export function listenForLongText(): void {
  document.addEventListener('click', (event) => { // perf-ok: 시작 파일이 listenOnce 로 탭마다 한 번만 부른다
    toggleOne(event, OPTIONS);
    toggleOne(event, NOTES);
  });
}

/** 화면을 갈아 끼울 때마다 새 단추에 건다. */
export function startLongText(): void {
  const allOptions = document.querySelector(OPTIONS.all);
  allOptions?.addEventListener('click', () => {
    allOptions.setAttribute('aria-expanded', String(toggleAll(allOptions, OPTIONS)));
  });
  const allNotes = document.querySelector(NOTES.all);
  allNotes?.addEventListener('click', (event) => {
    event.preventDefault();
    event.stopPropagation();
    toggleAll(allNotes, NOTES);
  });
  updateAllButton(OPTIONS);
  updateAllButton(NOTES);
}
