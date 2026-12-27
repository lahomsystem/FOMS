/** 새 화면의 조각들이 함께 쓰는 작은 도구. */
import { el } from '../el';
import type { Grouped, Letters, PicSlot, Plan, ReadyView, Scored, Template, View } from './types';

/** 틀의 이름. 알림 글과 틀 고르기가 같은 이름을 쓴다. */
const TEMPLATE_NAMES: Record<Template, string> = { band: '사진·상세를 위에', column: '사진·상세를 왼쪽에' };
/** 글자를 받지 못한 칸에 붙이는 딱지. */
const LETTERS: Record<Exclude<PicSlot, 'photo'>, string> = { main: 'A', iso: 'B', detail: 'B', plan: 'C', unsorted: '?' };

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
