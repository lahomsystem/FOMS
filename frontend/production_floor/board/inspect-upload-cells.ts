/** 검수 사진을 고르고 빼는 칸. 올리기 창과 [검수 완료] 창이 같이 쓴다. */

import { button, el } from '../lib/dom';
import { type Draft, type Photo, isDirty } from './inspect-upload-draft';

export const CAM = '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M4 8h3l2-3h6l2 3h3v11H4z"/><circle cx="12" cy="13" r="3.6"/></svg>';
const PIC = '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="3.5" y="4.5" width="17" height="15" rx="2"/><circle cx="9" cy="10" r="1.6"/><path d="m4 17 5-4 3 2.4 4-4.4 4.500 5"/></svg>';

/** 그림만 있는 단추에 읽어 줄 이름을 단다. */
export function labeledButton(cls: string, label?: string, text = ''): HTMLButtonElement {
  const node = button(cls, text);
  if (label) node.setAttribute('aria-label', label);
  return node;
}

function picker(kind: 'cam' | 'gal', icon: string, text: string): HTMLLabelElement {
  const label = el('label');
  const input = el('input');
  const isCamera = kind === 'cam';
  label.innerHTML = icon;
  label.appendChild(el('span', '', text));
  input.type = 'file';
  // 안드로이드에서는 삼성 갤러리의 앨범까지 고를 수 있게 한다.
  input.accept = !isCamera && /Android/i.test(navigator.userAgent) ? 'image/*,application/x-foms-gallery' : 'image/*';
  input.setAttribute('data-foms-no-capture', '');
  input.setAttribute('data-pp-insp-file', kind);
  if (isCamera) input.setAttribute('capture', 'environment');
  else input.multiple = true;
  label.appendChild(input);
  return label;
}

function photoCell(photo: Photo, index: number): HTMLElement {
  const cell = el('div', 'pp-insw__ph');
  const see = labeledButton('', `사진 ${index + 1} 크게 보기`);
  const image = el('img');
  const out = labeledButton('pp-insw__x', `사진 ${index + 1} 빼기`);
  image.src = photo.fresh ? photo.url : photo.thumb || photo.url;
  image.alt = '';
  see.setAttribute('data-pp-insp-dsee', String(index));
  see.appendChild(image);
  out.setAttribute('data-pp-insp-rm', String(index));
  out.appendChild(el('span', '', '×'));
  cell.append(see, out);
  if (photo.fresh) cell.appendChild(el('span', 'pp-insw__new', '새 사진'));
  return cell;
}

function photoGrid(photos: Photo[]): HTMLElement {
  if (!photos.length) return el('p', 'pp-insw__none', '아직 올린 사진이 없습니다.');
  const grid = el('div', 'pp-insw__grid');
  grid.append(...photos.map(photoCell));
  return grid;
}

/** 카메라가 열려 있는 동안 새로 만들면 찍은 사진이 들어오지 않으므로, 한 번 만든 칸을 계속 쓴다. */
function pickersIn(box: HTMLElement): HTMLElement {
  const made = box.querySelector<HTMLElement>('.pp-insw__pick');
  if (made) return made;
  const pick = el('div', 'pp-insw__pick');
  pick.append(picker('cam', CAM, '카메라로 찍기'), picker('gal', PIC, '갤러리에서 고르기'));
  box.textContent = '';
  box.appendChild(pick);
  return pick;
}

/** `save` 는 올리기 창의 저장 단추다. [검수 완료] 창은 확인 창의 단추를 쓰므로 null 이다. */
export function drawCells(draft: Draft, save: HTMLElement | null): void {
  const { box, items } = draft;
  const head = el('p', 'pp-insw__h');
  const pick = pickersIn(box);
  const fresh = items.filter((photo) => photo.fresh).length;
  head.appendChild(el('span', '', `${draft.fin ? '최종 검수 사진 ' : '올릴 사진 '}${items.length}장`));
  head.appendChild(el('small', '', '시공기사의 출고 · 시공 탭에 보입니다'));
  for (const node of Array.from(box.children)) if (node !== pick) node.remove();
  pick.before(head);
  pick.after(photoGrid(items));
  box.hidden = false;
  if (!save) return;
  save.textContent = fresh ? `사진 ${fresh}장 저장` : '저장';
  save.setAttribute('aria-disabled', String(!isDirty(draft)));
}
