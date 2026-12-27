/**
 * 파트가 섞인 화면에서 확인 창과 다시 그린 단추의 파트 이름을 카드의 파트로 고친다.
 * 확인 창과 단추는 판의 파트 이름 하나로 글을 짓기 때문이다.
 */

import { attr } from '../lib/dom';
import { root } from '../lib/home';
import { crew, modal } from '../lib/links';
import { boardHere } from './flow-place';

const PLAN_TEXTS = ['title', 'line', 'run', 'note'] as const;

const boardLabel = (): string => boardHere()?.cfg.label ?? '';

function relabel(text: string, label: string): string {
  const own = boardLabel();
  if (!text || !label || !own || label === own) return text;
  return text.replace(new RegExp(`(^|[\\s\\[(→·])${own}(?=[\\s\\u00a0]|$)`, 'g'), `$1${label}`);
}

/** 글만 든 요소의 글을 고친다. */
function relabelInside(node: Element, label: string): void {
  for (const child of [...node.children]) {
    if (child.children.length) relabelInside(child, label);
    else child.textContent = relabel(child.textContent ?? '', label);
  }
}

const labelOf = (part: string | undefined): string => (
  root.querySelector(`[data-pp-card][data-part="${part}"]`)?.getAttribute('data-part-label') ?? '');

export function relabelByCard(): void {
  const dialog = modal();
  const people = crew();
  if (!dialog || !people) return;
  const { plan, nowLine } = dialog;
  const { render } = people;
  dialog.plan = (action, card) => {
    const made = plan(action, card);
    // 여러 장을 한꺼번에 다루는 창은 카드가 없다.
    const label = (card as HTMLElement | null)?.getAttribute('data-part-label') ?? '';
    if (made && label) for (const name of PLAN_TEXTS) if (typeof made[name] === 'string') made[name] = relabel(made[name], label);
    return made;
  };
  dialog.nowLine = (mark) => relabel(nowLine(mark), mark ? labelOf(mark.part) : '');
  people.render = (card, box, options) => {
    const drawn = render(card, box, options);
    const label = attr(card, 'data-part-label');
    if (label && label !== boardLabel()) relabelInside(box, label);
    return drawn;
  };
}
