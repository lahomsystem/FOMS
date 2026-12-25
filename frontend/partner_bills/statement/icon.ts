/** 연필, 자, 톱니 아이콘 단추. */
import { el } from '../lib/dom';
import { lockWhile } from './page';

const ICONS = { pen: 'fa-pen', ruler: 'fa-ruler-horizontal', cog: 'fa-cog' };

export function icon(kind: keyof typeof ICONS, title: string, handler: () => unknown, on = false): HTMLButtonElement {
  const b = el('button', on ? 'is-on' : '');
  const i = el('i', 'fas ' + ICONS[kind]);
  i.setAttribute('aria-hidden', 'true');
  b.classList.add('foms-pse__ico');
  b.title = title;
  b.setAttribute('aria-label', title);
  b.appendChild(i);
  b.type = 'button';
  lockWhile(b, handler);
  return b;
}
