/** 크게 보기 아래 줄의 [도면 수정 요청]과 그 창에서 누르는 일. */

import { offer } from '../../shell/hub';
import { root } from '../lib/home';
import { board } from '../lib/links';
import type { PartRequest } from '../lib/pen-links';
import { takePhotos } from './request-photos';
import { send } from './request-send';
import { type PartRequestDraft, box, close, drawPicks, open, opened, part, showError } from './request-window';

/** 그사이 도면이 막혀 요청할 수 없게 됐으면 열지 않고 단추를 숨긴다. */
function openFromViewer(button: HTMLElement): void {
  const mark = board()?.current()?.querySelector<HTMLElement>('[data-pp-req]');
  if (mark && !mark.hidden) open(mark, button);
  else button.hidden = true;
}

/** 누른 한 장만 골라진다. 다시 눌러도 풀리지 않는다. */
function pick(request: PartRequestDraft, choice: Element): void {
  request.picked = { [Number(choice.getAttribute('data-pp-rq-no'))]: true };
  drawPicks(request);
  showError('');
}

function press(request: PartRequestDraft, target: Element): void {
  if (target === box || target.closest('[data-pp-rq-close]')) {
    close();
    return;
  }
  const choice = target.closest('[data-pp-rq-no]');
  if (choice) pick(request, choice);
  else if (target.closest('[data-pp-rq-add]')) part('file').click();
  else if (target.closest('[data-pp-rq-send]')) send(request);
}

export function startRequest(): void {
  if (!box) return;
  root.addEventListener('click', (event) => {
    const target = event.target as Element;
    const opener = target.closest<HTMLElement>('[data-pp-v-req]');
    if (opener) openFromViewer(opener);
    else if (opened) press(opened, target);
  });
  const input = part<HTMLInputElement>('file');
  input.addEventListener('change', () => {
    takePhotos(Array.from(input.files ?? []));
    // 같은 사진을 다시 골라도 알 수 있게 비운다.
    input.value = '';
  });
  box.addEventListener('keydown', (event) => {
    if (event.key !== 'Escape') return;
    // 문서까지 올라가면 뒤의 크게 보기도 닫힌다.
    event.stopPropagation();
    close();
  });
  offer<PartRequest>('FomsPartRequest', { open, state: () => opened });
}
