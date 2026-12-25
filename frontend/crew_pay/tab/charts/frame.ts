/** 그래프 셋이 들어갈 카드와, 막대에 올리면 뜨는 설명 풍선. */

import { add, make } from '../dom';
import { tipOf } from './shapes';
import type { Tip } from './shapes';

/** 쌓는 차례. 차례가 색 번호다. */
export const SERIES = ['시공비', '운임', '추가'] as const;

const HIT = '.s-ipc-hit';
/** 마우스에서 풍선까지의 거리. */
const TIP_GAP = 14;

export interface Frame {
  wrap: HTMLElement;
  people: HTMLElement;
  days: HTMLElement;
  categories: HTMLElement;
  dayTitle: HTMLElement;
  dayNote: HTMLElement;
  balloon: HTMLElement;
}

const swatch = (color: number): HTMLElement => make('i', `s-ipc-sw s-ipc-sw--${color}`);

function card(title: HTMLElement, note: HTMLElement, ...children: HTMLElement[]): HTMLElement {
  return add(make('div', 's-ipc-card'), title, note, ...children);
}

const titleOf = (text = ''): HTMLElement => make('h3', 's-ipc-title', text);
const noteOf = (text = ''): HTMLElement => make('div', 's-ipc-sub', text);
const place = (): HTMLElement => make('div', 's-ipc-box');

export function addFrame(root: HTMLElement): Frame {
  const frame: Frame = {
    wrap: make('div', 's-ipc'), people: place(), days: place(), categories: place(),
    dayTitle: titleOf(), dayNote: noteOf(), balloon: make('div', 's-ipc-tip'),
  };
  frame.balloon.hidden = true;
  frame.balloon.setAttribute('role', 'tooltip');
  const legend = add(make('div', 's-ipc-legend'), ...SERIES.map((name, at) => add(make('span'), swatch(at + 1), name)));
  const people = card(titleOf('시공자별 금액'), noteOf('시공비 + 운임 + 추가 · 많은 순 · 줄에 올리면 나눠서 보입니다'), frame.people);
  people.classList.add('s-ipc-card--tall');
  add(frame.wrap, people,
    card(frame.dayTitle, frame.dayNote, legend, frame.days),
    card(titleOf('제품 분류별 비중'), noteOf('시공비 기준 · 줄에 올리면 금액이 나옵니다'), frame.categories),
    frame.balloon);
  root.textContent = '';
  root.appendChild(frame.wrap);
  return frame;
}

function fillBalloon(balloon: HTMLElement, { title, rows }: Tip): void {
  balloon.textContent = '';
  add(balloon, make('b', '', title), ...rows.map(([name, text, color]) =>
    add(make('div', 's-ipc-tip-row'), color && swatch(color), name + (text ? ` ${text}` : ''))));
}

/** 마우스가 있으면 그 옆에, Tab 으로 왔으면 막대 위 한가운데에 둔다. */
function placeBalloon({ wrap, balloon }: Frame, group: Element, mouse: MouseEvent | null): void {
  const area = wrap.getBoundingClientRect();
  const bar = group.getBoundingClientRect();
  const at = mouse?.clientX ? { x: mouse.clientX, y: mouse.clientY } : { x: bar.left + bar.width / 2, y: bar.top };
  // 잰 자리는 배율이 곱해진 크기라, CSS 에 적을 때는 나눈다.
  const zoom = parseFloat(window.getComputedStyle(document.body).zoom) || 1;
  balloon.style.setProperty('--tx', `${Math.round((at.x - area.left) / zoom + TIP_GAP)}px`);
  balloon.style.setProperty('--ty', `${Math.round((at.y - area.top) / zoom + TIP_GAP)}px`);
}

/** 가리킨 막대의 설명을 띄운다. 막대가 아니면 거짓을 준다. */
export function showBalloon(frame: Frame, target: EventTarget | null, mouse: MouseEvent | null): boolean {
  const group = target instanceof Element ? target.closest(HIT) : null;
  const tip = group && tipOf(group);
  if (!tip) return false;
  fillBalloon(frame.balloon, tip);
  placeBalloon(frame, group, mouse);
  frame.balloon.hidden = false;
  return true;
}
