/** 이름판의 이름 단추와, 저장한 뒤의 시공자 칸을 그린다. */
import type { Html } from '../../shell/html';
import { NOTHING, html, setHtml } from '../../shell/html';
import { fmt } from '../item-workers/items';
import type { BoardPerson } from './name-people';
import { cellNames, ensurePerson, everyone, isAsCell, nameOf, shownPeople } from './name-people';

const KIND: Record<string, string> = { partner: '협력사 시공', outsource: '외주 시공' };

/** 이보다 적은 자수는 적지 않는다. */
const LEAST_UNITS = 0.05;

/** 시공자 칸에는 두 명까지만 적고, 더 있으면 `외 n` 을 붙인다. */
const SHOWN = 2;

function personLine({ off, count, units }: BoardPerson): string {
  if (off) return '쉼';
  return `${count}건${units > LEAST_UNITS ? ` · ${fmt(units)}자` : ''}`;
}

/** 쉬는 사람은 누를 수 없다. 이미 들어 있으면 뺄 수 있게 둔다. */
function nameButton(person: BoardPerson, isOn: boolean): Html {
  const { name, color_index: color, over } = person;
  const off = person.off && !isOn;
  const state = `${isOn ? ' is-on' : ''}${off ? ' is-off' : ''}`;
  const small = over && !person.off ? html`<small class="is-over">${personLine(person)}</small>` : html`<small>${personLine(person)}</small>`;
  return html`<button type="button" class="foms-ship-names__nb${state}" data-ship-name="${name}" data-ship-color="${color}"${off ? ' disabled' : ''} aria-pressed="${String(isOn)}"><b>${name}</b>${small}</button>`;
}

function separateButton(person: BoardPerson, isOn: boolean): Html {
  const { sep, color_index: color, count } = person;
  const name = nameOf(person);
  const kind = KIND[sep ?? ''];
  const badge = kind ? html`<span class="ship-sep-kb" data-sep-kind="${sep}">${kind}</span>` : NOTHING;
  return html`<button type="button" class="foms-ship-names__nb foms-ship-names__nb--sep${isOn ? ' is-on' : ''}" data-ship-name="${name}" data-ship-color="${color}" aria-pressed="${String(isOn)}">
    <b>${name}</b>
    <span class="foms-ship-names__k">${badge}<small>${Math.max(0, Number(count) || 0)}건</small></span>
    </button>`;
}

/** 외주 · 협력사 묶음이 함께 보일 때만 우리 시공자 위에 붙이는 머리. */
function ourHead(): Html {
  const day = document.getElementById('shipment-dashboard-config')?.getAttribute('data-selected-date') ?? '';
  const shown = /^\d{4}-\d{2}-\d{2}$/.test(day) ? `${day.slice(5)} ` : '';
  return html`<div class="foms-ship-names__sub foms-ship-names__sub--our">우리 시공자 <small>${shown}건수 · 자수</small></div>`;
}

const separateGroup = (people: readonly BoardPerson[], on: readonly string[]): Html =>
  html`<div class="foms-ship-names__sub foms-ship-names__sub--sep">별도 시공 <small>고르면 그 품목 자수가 빠져요</small></div>
    <div class="foms-ship-names__grid foms-ship-names__grid--sep">${people.map((person) => separateButton(person, on.includes(nameOf(person))))}</div>`;

/** 표시(`mark`)를 단 자리. 없으면 만들어 `put` 으로 끼운다. */
function slot(panel: Element, mark: string, put: (made: Element) => void): Element {
  const there = panel.querySelector(`[${mark}]`);
  if (there) return there;
  const made = document.createElement('div');
  made.setAttribute(mark, '');
  put(made);
  return made;
}

/** 외주 · 협력사 묶음을 이름 단추 아래에 그린다. AS 줄이거나 그런 사람이 없으면 치운다. */
function drawSeparate(panel: Element, grid: Element, on: readonly string[], isAs: boolean): void {
  const people = isAs ? [] : everyone().filter(({ sep }) => sep);
  if (!people.length) {
    for (const old of panel.querySelectorAll('[data-ship-our-head], [data-ship-sep-group]')) old.remove();
    return;
  }
  setHtml(slot(panel, 'data-ship-our-head', (made) => grid.before(made)), ourHead());
  setHtml(slot(panel, 'data-ship-sep-group', (made) => grid.after(made)), separateGroup(people, on));
}

/** 이름판의 이름 단추를 모두 다시 그린다. */
export function drawNames(panel: Element, cell: Element): void {
  const grid = panel.querySelector('.foms-ship-names__grid');
  if (!grid) return;
  const on = cellNames(cell);
  const isAs = isAsCell(cell);
  setHtml(grid, html`${shownPeople(on, isAs).map((person) => nameButton(person, on.includes(nameOf(person))))}`);
  drawSeparate(panel, grid, on, isAs);
}

/** 저장한 이름을 시공자 칸에 적는다. */
export function drawCell(cell: Element, names: readonly string[]): void {
  cell.setAttribute('data-workers', JSON.stringify(names));
  cell.classList.add('is-top', 'is-bottom');
  cell.classList.toggle('is-empty', !names.length);
  if (!names.length) {
    setHtml(cell, html`<span class="foms-tablet-shipgrid__add">＋ 시공자</span>`);
    return;
  }
  const more = names.length > SHOWN ? ` 외 ${names.length - SHOWN}` : '';
  setHtml(cell, html`${names.slice(0, SHOWN).map((name, i) =>
    html`<span class="foms-tablet-shipgrid__who" data-ship-color="${ensurePerson(name).color_index}">${name}${i === SHOWN - 1 ? more : ''}</span>`)}`);
}
