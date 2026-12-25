/**
 * 이름표 — WebGL 글자가 아니라 SVG 를 겹쳐 그려 한글이 깨지지 않게 하고, 고른 항목과 이웃만 보인다.
 *
 * 자리는 매 장면 바뀌는 3D 투영이라 CSS 로는 줄 수 없어 SVG 묶음(g)의 transform 속성을 바꾼다(인라인 스타일은
 * 만지지 않는다). 겹치면 오른쪽 → 왼쪽 → 위 → 아래 → 한 줄씩 비켜 첫 빈자리를 찾고, 없으면 흐리게 겹쳐 둔다.
 */
import type { Named, Projected } from './types';

interface Entry {
  idx: number;
  g: Element;
  main: boolean;
  w: number;
  h: number;
}

interface Box {
  x0: number;
  y0: number;
  x1?: number;
  y1?: number;
}

export interface Labels {
  set(sel: Named | null, neighbours: Named[]): void;
  update(project: (idx: number) => Projected | null): void;
  clear(): void;
  count(): number;
}

const SVG = 'http://www.w3.org/2000/svg';
const MAX_LABELS = 40;
const PAD_X = 6;
const HEIGHT = 20;

function node(tag: string, cls?: string): SVGElement {
  const el = document.createElementNS(SVG, tag) as SVGElement;
  if (cls) el.setAttribute('class', cls);
  return el;
}

function make(svg: Element, item: Named, main: boolean): Entry {
  const g = node('g', 'brain3d-label brain-type--' + item.type + (main ? ' is-main' : ''));
  const box = node('rect', 'brain3d-label__box');
  const dot = node('circle', 'brain3d-label__dot');
  const text = node('text', 'brain3d-label__text') as SVGTextContentElement;
  text.textContent = item.name;
  text.setAttribute('x', String(PAD_X + 10));
  text.setAttribute('y', '14');
  dot.setAttribute('cx', String(PAD_X + 3));
  dot.setAttribute('cy', '10');
  dot.setAttribute('r', '3.5');
  box.setAttribute('height', String(HEIGHT));
  box.setAttribute('rx', '5');
  g.appendChild(box);
  g.appendChild(dot);
  g.appendChild(text);
  svg.appendChild(g);
  const width = Math.ceil((text.getComputedTextLength ? text.getComputedTextLength() : item.name.length * 12) + PAD_X * 2 + 10);
  box.setAttribute('width', String(width));
  return { idx: item.idx, g: g, main: main, w: width, h: HEIGHT };
}

function spotsFor(e: Entry, p: Projected): number[][] {
  const spots = [[p.x + 9, p.y - e.h / 2], [p.x - 9 - e.w, p.y - e.h / 2], [p.x - e.w / 2, p.y - e.h - 8],
               [p.x - e.w / 2, p.y + 8]];
  for (let k = 1; k <= 3; k++) {
    const dy = k * (e.h + 3);
    spots.push([p.x + 9, p.y - e.h / 2 + dy], [p.x + 9, p.y - e.h / 2 - dy],
               [p.x - 9 - e.w, p.y - e.h / 2 + dy], [p.x - 9 - e.w, p.y - e.h / 2 - dy]);
  }
  return e.main ? spots.slice(0, 1) : spots;
}

/** 겹치지 않는 첫 빈자리에 이름표를 놓는다. 놓은 자리는 placed 에 쌓는다. */
function place(e: Entry, p: Projected | null, placed: Box[]): void {
  if (!p) { e.g.classList.add('is-hidden'); return; }
  let pick: Box | null = null;
  spotsFor(e, p).some(function (s) {
    const box = { x0: s[0]!, y0: s[1]!, x1: s[0]! + e.w, y1: s[1]! + e.h };
    const free = e.main || !placed.some(function (b) {
      return box.x0 < b.x1! && box.x1 > b.x0 && box.y0 < b.y1! && box.y1 > b.y0;
    });
    if (free) pick = box;
    return free;
  });
  let at = pick as Box | null;
  e.g.classList.toggle('is-crowded', !at);
  e.g.classList.remove('is-hidden');
  if (at) placed.push(at);
  else at = { x0: p.x + 9, y0: p.y - e.h / 2 };
  e.g.setAttribute('transform', 'translate(' + Math.round(at.x0) + ' ' + Math.round(at.y0) + ')');
}

export function create(svg: Element): Labels {
  let entries: Entry[] = [];

  function clear(): void {
    entries.forEach(function (e) { e.g.remove(); });
    entries = [];
  }

  return {
    /** sel = {idx, name, type}, neighbours = 같은 꼴 배열(중복 없이). */
    set: function (sel: Named | null, neighbours: Named[]): void {
      clear();
      if (!sel) return;
      entries.push(make(svg, sel, true));
      neighbours.slice(0, MAX_LABELS - 1).forEach(function (it) { entries.push(make(svg, it, false)); });
    },
    /** 매 장면 자리 맞추기 — project 가 null 이면 카메라 뒤. 고른 항목과 가까운 것이 먼저 자리를 잡는다. */
    update: function (project: (idx: number) => Projected | null): void {
      if (!entries.length) return;
      const placed: Box[] = [];
      const ordered = entries.map(function (e) { return { e: e, p: project(e.idx) }; }).sort(function (a, b) {
        return (Number(b.e.main) - Number(a.e.main)) || ((a.p ? a.p.depth : 9) - (b.p ? b.p.depth : 9));
      });
      ordered.forEach(function (o) { place(o.e, o.p, placed); });
    },
    clear: clear,
    count: function (): number { return entries.length; }
  };
}
