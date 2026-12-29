/** PC 도면 목록 창의 도면 한 장을 그린다. */

import { button, el } from '../lib/dom';
import type { PartRow } from '../lib/sheet-links';
import { raw } from '../lib/words';
import { ACT, canWrite } from './sheet-page';

export function actButton(text: string, act: string, key = '', primary = false): HTMLButtonElement {
  const node = button(`foms-prod-home__btn fpc-sheet__btn${primary ? ' foms-prod-home__btn--pri' : ''}`, text);
  node.setAttribute(ACT, act);
  node.setAttribute('data-label', text);
  if (key) node.setAttribute('data-key', key);
  return node;
}

/** 엣지 색 이름표. 색이 없으면 도면에서 확인하라고 적는다. */
function colorNode({ segs }: NonNullable<PartRow['color']>): HTMLElement {
  const line = el('p', `fpc-sheet__color${segs.length ? '' : ' is-none'}`);
  const names = line.appendChild(el('b', '', segs.length ? '' : '색은 도면에서 확인해 주세요'));
  segs.forEach(({ text, rare }, index) => {
    if (index) names.append(' · ');
    names.append(raw(el('span', rare ? 'is-rare' : '', text)));
  });
  return line;
}

function pictureNode(row: PartRow): HTMLElement {
  const link = Object.assign(el('a', `fpc-sheet__pic${row.thumb ? '' : ' is-file'}`), { href: row.view_url || '#', target: '_blank', rel: 'noopener' });
  link.setAttribute('aria-label', `${row.label} 크게 보기`);
  if (!row.thumb) {
    const kind = (row.filename || row.key).split('.').pop() ?? '';
    link.append(el('b', '', kind.toUpperCase()));
    return link;
  }
  const picture = Object.assign(el('img'), { alt: '', loading: 'lazy', decoding: 'async' });
  picture.addEventListener('error', () => picture.replaceWith(el('span', 'fpc-sheet__broken', '그림을 못 불러왔어요')));
  picture.src = row.thumb;
  link.append(picture);
  return link;
}

function nameNode(row: PartRow): HTMLElement {
  const name = el('p', 'fpc-sheet__nm');
  name.append(el('b', '', row.label), raw(el('span', '', row.item)));
  if (row.factory_label) name.append(el('em', `foms-fac foms-fac--${row.factory === 2 ? 2 : 1}`, row.factory_label));
  if (row.hold) name.append(Object.assign(el('span', 'foms-hold-tag', '보류'), { title: row.hold }));
  return name;
}

function linesNode(lines: readonly string[]): HTMLElement {
  const node = el('p', 'fpc-sheet__meta');
  node.append(...lines.map((line) => el('span', '', line)));
  return node;
}

function blockNode({ kind, text, why }: NonNullable<PartRow['block']>): HTMLElement {
  const node = el('p', `fpc-sheet__blk is-${kind}`, text);
  node.title = why ?? '';
  return node;
}

/** 저장하지 못한 까닭을 적을 빈칸. */
function errorNode(): HTMLElement {
  const node = el('p', 'fpc-sheet__err');
  node.hidden = true;
  node.setAttribute('role', 'alert');
  return node;
}

function mainNode(row: PartRow): HTMLElement {
  const main = el('div', 'fpc-sheet__main');
  if (row.color) main.append(colorNode(row.color));
  main.append(nameNode(row));
  if (row.lines?.length) main.append(linesNode(row.lines));
  if (row.handed) main.append(el('p', 'fpc-sheet__chg', row.handed));
  if (row.block) main.append(blockNode(row.block));
  main.append(errorNode());
  return main;
}

function stateNode(row: PartRow): HTMLElement {
  const node = el('span', `fpc-sheet__st is-${row.state}`, row.word);
  if (row.note) node.append(el('small', '', row.note));
  return node;
}

export function rowNode(row: PartRow): HTMLElement {
  const node = el('li', `fpc-sheet__row is-${row.state}`);
  node.setAttribute('data-key', row.key);
  node.append(pictureNode(row), mainNode(row), stateNode(row));
  if (canWrite() && row.act) {
    const checks = row.act === 'check';
    node.append(actButton(checks ? '완료 처리' : '완료 취소', row.act, row.key, checks));
  }
  return node;
}
