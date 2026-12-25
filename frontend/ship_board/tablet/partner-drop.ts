/** 태블릿에서 협력사 희망 판을 위 줄 바로 아래로 내려오는 서랍으로 여닫는다. 화면을 열 때는 늘 닫혀 있다. */
import { stopWhenRemoved } from '../../shell/screen';
import { pageZoom } from '../../shell/zoom';
import { listenOnDocument, pressFirst } from '../lib/listen';

const OPEN = 'is-prb-drop-open';
const TOGGLE = '[data-prb-drop-toggle]';

/** 서랍을 위 줄의 아래 끝에 맞추고 화면만큼 넓힌다. 잰 값은 보이는 크기라 배율로 나눠 적는다. */
function place(root: HTMLElement): void {
  const zoom = pageZoom();
  const { left, top, width } = root.getBoundingClientRect();
  const barBottom = root.querySelector('.foms-ship-pcbar')?.getBoundingClientRect().bottom ?? top;
  root.style.setProperty('--prb-drop-top', `${Math.max(0, barBottom) / zoom}px`);
  root.style.setProperty('--prb-drop-left', `${left / zoom}px`);
  root.style.setProperty('--prb-drop-width', `${width / zoom}px`);
}

export function startPartnerDrop(root: HTMLElement): void {
  const isOpen = (): boolean => root.classList.contains(OPEN);
  const setOpen = (open: boolean): void => {
    if (open) place(root);
    root.classList.toggle(OPEN, open);
    for (const button of root.querySelectorAll(TOGGLE)) button.setAttribute('aria-expanded', String(open));
  };
  const close = (): void => setOpen(false);
  // 시공일 정하기 창이 떠 있으면 이번 Esc 는 그 창만 닫게 둔다. 그 창이 닫히기 전에 보려고 잡는 차례(capture)에 듣는다.
  const onKey = ({ key }: KeyboardEvent): void => {
    if (key === 'Escape' && isOpen() && !document.getElementById('prb-pop')) close();
  };
  const onResize = (): void => {
    if (isOpen()) place(root);
  };

  listenOnDocument(root, {
    click: ({ target }) => {
      if (target instanceof Element) pressFirst(target, { [TOGGLE]: () => setOpen(!isOpen()), '[data-prb-drop-scrim], [data-prb-drop-close]': close });
    },
    'foms:erp-shell-fragment-swapped': close,
  });
  document.addEventListener('keydown', onKey, true);
  window.addEventListener('resize', onResize);
  stopWhenRemoved(root, [
    () => document.removeEventListener('keydown', onKey, true),
    () => window.removeEventListener('resize', onResize),
  ]);
}
