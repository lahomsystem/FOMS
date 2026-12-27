/** 이름판 맨 위의 품목 체크 목록. 체크한 품목에 같은 시공자를 한 번에 넣는다. */
import type { Html } from '../../shell/html';
import { html, setHtml } from '../../shell/html';
import { paint } from './cells';
import { foldBack } from './fold';
import type { Item, Person } from './items';
import { btns, fmt, holder, indexOf, isItemCell, itemsOf } from './items';
import type { MovedRefs } from './refs-event';
import type { Picked } from './rules';
import { MAX, merged, nextList, onAdd, ourNamesFirst, prechecked } from './rules';

/** 저장한 뒤 서버가 돌려준 품목마다의 시공자. */
interface SavedWorkers {
  item_workers?: Record<string, string[]>;
}

/** 이름판이 해 주는 일. */
export interface NameBoard {
  /** 저장하지 못했으면 까닭을 판에 적고 `null` 을 준다. */
  post: (cell: HTMLElement, body: { item_workers: Record<string, string[]> }) => Promise<SavedWorkers | null>;
  msg: (text: string) => void;
  /** 이름 단추를 다시 그린다. */
  grid: () => void;
  person: (name: string) => Person;
  people: () => Person[];
}

interface Opened extends Picked {
  pop: HTMLElement;
  /** 판을 연 단추. */
  cell: HTMLElement;
  /** 단추를 감싼 칸. */
  td: HTMLElement;
  board: NameBoard;
}

let opened: Opened | null = null;

function checkRow({ name, units, who }: Item, k: number, checked: boolean): Html {
  return html`<button type="button" class="ship-iw-chk" role="checkbox" aria-checked="${String(checked)}" data-iw-chk="${k}">
    <span class="ship-iw-chk__box" aria-hidden="true">${checked ? '✓' : ''}</span>
    <span class="ship-iw-chk__p">${name}</span>
    <b class="ship-iw-chk__w">${fmt(units)}자</b>
    <span class="ship-iw-chk__who">${who.length ? who.join(', ') : '미정'}</span>
    </button>`;
}

function drawHint({ pop, items, checked }: Opened): void {
  const hint = pop.querySelector('.foms-ship-names__hint');
  if (!hint) return;
  const all = checked.length === items.length;
  const units = items.reduce((sum, item, k) => sum + (checked.includes(k) ? item.units : 0), 0);
  hint.textContent = `품목 ${all ? `${items.length}개 모두` : `${checked.length}개`} · ${fmt(units)}자에 넣어요`;
  hint.classList.toggle('is-item', !all);
}

function draw(panel: Opened): void {
  const list = panel.pop.querySelector('.ship-iw-chks');
  if (list) setHtml(list, html`${panel.items.map((item, k) => checkRow(item, k, panel.checked.includes(k)))}`);
  drawHint(panel);
  for (const button of btns(panel.td)) button.classList.toggle('is-picked', panel.checked.includes(indexOf(button)));
}

/** 이름판을 열 때 부른다. 품목이 둘 넘게 나뉜 칸이면 체크 목록을 이름 단추 앞에 넣는다. */
export function open(pop: HTMLElement, cell: HTMLElement, board: NameBoard): void {
  opened = null;
  const td = holder(cell);
  if (!td || !isItemCell(cell)) return;
  const items = itemsOf(td);
  const i = indexOf(cell) || 0;
  if (items.length < 2 || !items[i]) return;
  opened = { pop, cell, td, items, i, checked: prechecked(items, i), replace: merged(items, i), board };
  const list = document.createElement('div');
  list.className = 'ship-iw-chks';
  list.setAttribute('role', 'group');
  list.setAttribute('aria-label', '넣을 품목');
  pop.querySelector('.foms-ship-names__grid')?.before(list);
  draw(opened);
}

/**
 * 이름판에 적힌 사람마다의 건수와 자수를 더하거나(1) 뺀다(-1).
 * 품목이 여럿이어도 건수는 주문 하나에 1 이다. 자수는 품목마다 그 품목의 우리 시공자 수로 나눈다.
 */
function tally({ items, board }: Opened, lists: readonly string[][], sign: 1 | -1): void {
  const counted = new Set<string>();
  lists.forEach((who, k) => {
    const ours = who.filter((name) => !board.person(name).sep);
    for (const name of who) {
      const person = board.person(name);
      if (!counted.has(name)) person.count = Math.max(0, person.count + sign);
      counted.add(name);
      if (ours.includes(name)) person.units = Math.max(0, person.units + sign * (items[k]?.units ?? 0) / ours.length);
      person.over = person.capacity != null && person.units > person.capacity;
    }
  });
}

const whoOf = (items: readonly Item[]): string[][] => items.map(({ who }) => who);

/** 고른 품목(`targets`)의 시공자를 모두 `next` 로 바꾸는 요청을 한 번 보낸다. */
async function send(panel: Opened, targets: readonly number[], next: string[]): Promise<void> {
  const { cell, td, items, board } = panel;
  const before = whoOf(items);
  const wanted = Object.fromEntries(items.filter((_, k) => targets.includes(k)).map(({ ref }) => [ref, next]));
  const saved = await board.post(cell, { item_workers: wanted });
  if (!saved || opened !== panel) return;
  panel.replace = false;
  items.forEach((item, k) => {
    const names = saved.item_workers?.[item.ref];
    if (Array.isArray(names)) item.who = [...names];
    else if (targets.includes(k)) item.who = [...next];
  });
  tally(panel, before, -1);
  tally(panel, whoOf(items), 1);
  paint((td.closest('[data-order-id]') ?? td).getAttribute('data-order-id') ?? '', items, board.person);
  board.grid();
  draw(panel);
}

/** 이름을 눌렀을 때 부른다. `null` 은 [비우기]다. */
export function pick(name: string | null): void {
  if (!opened) return;
  const { items, i, checked, replace, board } = opened;
  const people = board.people();
  const next = nextList(items[i]?.who ?? [], name, replace, people);
  if (next.length > MAX) board.msg(`한 품목에 ${MAX}명까지 넣을 수 있어요`);
  else void send(opened, [...checked], ourNamesFirst(next, people));
}

function uncheck(panel: Opened, k: number): void {
  if (panel.checked.length === 1) {
    panel.board.msg('품목을 하나는 골라야 해요.');
    return;
  }
  panel.checked = panel.checked.filter((other) => other !== k);
  draw(panel);
}

/** 체크 목록의 줄을 눌렀을 때 부른다. 더하면 누른 칸의 이름이 바로 들어가고, 빼면 그 품목의 이름은 그대로 둔다. */
export function check(k: number): void {
  if (!opened?.items[k]) return;
  opened.board.msg('');
  if (opened.checked.includes(k)) {
    uncheck(opened, k);
    return;
  }
  opened.checked = [...opened.checked, k].sort((a, b) => a - b);
  draw(opened);
  const names = onAdd(opened, k);
  if (names) void send(opened, [k], names);
}

/** 이름판을 닫을 때 부른다. */
export function close(changed: boolean): void {
  if (opened) for (const button of btns(opened.td)) button.classList.remove('is-picked');
  opened = null;
  foldBack(changed);
}

/** 열린 판이 든 품목 참조도 새것으로 바꾼다. */
export function renameOpened(moved: MovedRefs): void {
  for (const item of opened?.items ?? []) item.ref = moved[item.ref] || item.ref;
}
