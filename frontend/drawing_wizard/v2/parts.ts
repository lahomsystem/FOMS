/** 새 화면의 조각들이 함께 쓰는 작은 도구. */
import type { Sheet } from '../core/types';
import { el } from '../el';
import type { CheckView, Grouped, IdSet, Letters, Mode, Percents, PicSlot, Plan, Scored, Template, V2Settings } from './types';

/** 틀의 이름. 알림 글과 틀 고르기가 같은 이름을 쓴다. */
const TEMPLATE_NAMES: Record<Template, string> = { band: '사진·상세를 위에', column: '사진·상세를 왼쪽에' };
/** 글자를 받지 못한 칸에 붙이는 딱지. */
const LETTERS: Record<Exclude<PicSlot, 'photo'>, string> = { main: 'A', iso: 'B', detail: 'B', plan: 'C', unsorted: '?' };

/** 화면을 그릴 때 조각마다 받는 것. */
export interface View extends CheckView {
  pct: Percents;
  /** 가장 작게 줄어든 그림. 사진과 종류를 고르기 전 그림은 치지 않는다. */
  minId: string | null;
  minPct: number | null;
  /** 저절로 고른 실측 사진. */
  autoPhoto: IdSet;
  /** 시트의 수. */
  sheets: number;
  mode: Mode;
  settings: V2Settings;
  /** 마지막으로 배치한 시트의 id. 아직 없으면 빈 글자다. */
  arrangedOn: string;
  /** 종이에 함께 찍히는 자리. */
  layer: HTMLElement | null;
  /** 화면에만 보이는 자리. */
  badges: HTMLElement | null;
  pageTotal: HTMLElement | null;
}

/** 시트를 열어 계획까지 세운 화면. */
export interface ReadyView extends View { sheet: Sheet; plan: Plan }

export function byId<T extends HTMLElement = HTMLElement>(id: string): T | null { return document.getElementById(id) as T | null; }

export function every(selector: string): HTMLElement[] { return Array.from(document.querySelectorAll<HTMLElement>(selector)); }

export function button(label: string | null, cls: string, onClick: () => void, aria?: string): HTMLButtonElement {
  const b = el('button', cls, label);
  b.type = 'button';
  if (aria) { b.setAttribute('aria-label', aria); }
  b.addEventListener('click', onClick);
  return b;
}

/** Enter 를 누르면 할 일을 묶는다. 엔터 글쇠의 원래 일은 막는다. */
export function onEnter(input: HTMLInputElement, act: () => void): void {
  input.addEventListener('keydown', function (e) { if (e.key === 'Enter') { e.preventDefault(); act(); } });
}

export function percent(v: number): string { return Math.round(v * 100) + '%'; }

export function templateName(t: Template | ''): string { return t ? TEMPLATE_NAMES[t] : ''; }

export function letterOf(letters: Letters, key: Exclude<PicSlot, 'photo'>): string { return letters[key] || LETTERS[key]; }

export function isReady(view: View): view is ReadyView { return !!(view.sheet && view.plan); }

/** 지금 놓인 틀. 아직 칸으로 정리하지 않았으면 놓을 틀이다. */
export function shownLayout(plan: Plan): Scored | null {
  const { out, template } = plan, now = template === 'band' || template === 'column' ? out[template] : null;
  return now || (out.best ? out[out.best] : null);
}

/** 종이에 놓인 그림의 수. 실측 사진은 뺀다. */
export function pictureCount(g: Grouped): number { return g.main.length + g.iso.length + g.detail.length + g.plan.length + g.unsorted.length; }

/** 칸에서 가장 작게 줄어든 그림의 비율과 그 색. 시트에서 가장 작은 그림이 들었으면 주황이다. */
export interface Pill { text: string; tone: string }

export function lowestOf(slot: PicSlot, view: ReadyView): Pill | null {
  const list = view.plan.g[slot], ps = list.map(function (o) { return view.pct[o.id] ?? 0; }).filter(function (v) { return v > 0; });
  if (!ps.length) { return null; }
  const hasMin = list.some(function (o) { return o.id === view.minId; });
  return { text: percent(Math.min.apply(null, ps)), tone: hasMin ? 'orange' : (slot === 'main' || slot === 'iso' ? 'blue' : 'gray') };
}
