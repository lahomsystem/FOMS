/** 분류별 고르기 창. 화면에 하나만 만들어 칸마다 다시 채워 쓴다. */
import { hear } from '../base/leaving';
import { followScroll, placePanel } from './category-position';
import { button, createGroup, createShell, element, setGroupOpen, setPanelKind, type Shell } from './shell';

interface Choice {
  value: string;
  text: string;
}

interface Overlay extends Shell {
  body: HTMLElement;
  trigger: HTMLElement | null;
  stopFollowing: (() => void) | null;
}

let overlay: Overlay | null = null;

function reposition(): void {
  if (overlay?.trigger) placePanel(overlay.panel, overlay.trigger);
}

export function closePanel(): void {
  if (!overlay) return;
  overlay.stopFollowing?.();
  overlay.stopFollowing = null;
  overlay.backdrop.classList.remove('is-open');
  overlay.panel.classList.remove('is-open', 'wd-cat-panel--above');
  document.body.classList.remove('wd-cat-open');
  overlay.trigger = null;
}

function onResize(): void {
  if (!overlay?.trigger) return;
  setPanelKind(overlay.panel, 'wd-cat', 'dropdown');
  reposition();
}

function ensureOverlay(): Overlay {
  if (overlay) return overlay;
  const shell = createShell('wd-cat', closePanel);
  const body = element('div', 'wd-cat-panel__body');
  shell.panel.append(body);
  document.body.append(shell.backdrop, shell.panel);
  overlay = { ...shell, body, trigger: null, stopFollowing: null };
  // 창이 하나뿐이라 듣기도 처음 열 때 한 번만 단다.
  hear(window, 'resize', onResize);
  hear(document, 'keydown', (event) => {
    if (event.key === 'Escape') closePanel();
  });
  return overlay;
}

function choicesIn(parent: ParentNode): Choice[] {
  return Array.from(parent.querySelectorAll('option'), (option) => ({ value: option.value, text: option.textContent || '' }));
}

/** 고른 값을 칸에 넣고, 사람이 고른 것처럼 알린다. */
function choose(select: HTMLSelectElement, value: string, chosen: () => void): void {
  select.value = value;
  select.dispatchEvent(new Event('input', { bubbles: true }));
  select.dispatchEvent(new Event('change', { bubbles: true }));
  chosen();
  closePanel();
}

type Row = (choice: Choice) => HTMLButtonElement;

function fillGroup(body: HTMLElement, node: HTMLOptGroupElement, current: string, row: Row): void {
  const choices = choicesIn(node);
  if (!choices.length) return;
  const { group, header, list } = createGroup('wd-cat', node.getAttribute('label'), choices.length);
  list.append(...choices.map(row));
  const expand = (open: boolean) => {
    setGroupOpen(group, list, open);
    if (overlay?.trigger) window.requestAnimationFrame(reposition);
  };
  header.addEventListener('click', () => expand(!group.classList.contains('is-open')));
  body.append(group);
  expand(choices.some(({ value }) => value === current));
}

/** 묶이지 않은 것을 먼저 놓고 묶음을 뒤에 놓는다. */
function fillBody(body: HTMLElement, select: HTMLSelectElement, chosen: () => void): void {
  body.textContent = '';
  const current = select.value;
  const row: Row = ({ value, text }) =>
    button(`wd-cat-opt${value === current ? ' is-selected' : ''}`, text, () => choose(select, value, chosen));
  const children = Array.from(select.children);
  for (const node of children.filter((child) => child.tagName === 'OPTION') as HTMLOptionElement[]) {
    const made = row({ value: node.value, text: node.textContent || '' });
    if (node.value === '') made.classList.add('wd-cat-opt--placeholder');
    body.append(made);
  }
  for (const node of children.filter((child) => child.tagName === 'OPTGROUP') as HTMLOptGroupElement[]) {
    fillGroup(body, node, current, row);
  }
}

/** `chosen` 은 고른 뒤 단추 글을 새로 쓰는 일이다. */
export function openPanel(select: HTMLSelectElement, trigger: HTMLElement, chosen: () => void): void {
  const opened = ensureOverlay();
  opened.trigger = trigger;
  opened.title.textContent = trigger.getAttribute('data-wd-cat-title') || '선택';
  fillBody(opened.body, select, chosen);
  opened.backdrop.classList.add('is-open');
  opened.panel.classList.add('is-open');
  setPanelKind(opened.panel, 'wd-cat', 'dropdown');
  document.body.classList.add('wd-cat-open');
  opened.stopFollowing?.();
  opened.stopFollowing = followScroll(trigger, reposition);
  reposition();
  // 창이 뜬 뒤라야 펼친 높이가 제대로 나온다.
  opened.panel.querySelectorAll<HTMLElement>('.wd-cat-group.is-open .wd-cat-group__list').forEach((list) => {
    list.style.maxHeight = `${list.scrollHeight}px`;
  });
  window.requestAnimationFrame(reposition);
}
