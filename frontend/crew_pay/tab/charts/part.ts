/** 펴고 접는 그래프. 펴 둔 동안에만 그리고, 창 크기가 바뀌면 폭에 맞춰 다시 그린다. */

import { need } from '../dom';
import type { Parts } from '../parts';
import type { State, Tab } from '../state';
import { drawMonth, drawYear } from './figures';
import { addFrame, showBalloon } from './frame';
import type { Frame } from './frame';

const RESIZE_WAIT_MS = 150;

const DAY_WORDS: Readonly<Record<State['mode'], readonly [title: string, note: string]>> = {
  year: ['월별 금액', '한 달씩 보여 줍니다'],
  month: ['날짜별 금액', '월 보기는 하루씩 보여 줍니다'],
  day: ['날짜별 금액', '고른 날만 채워집니다'],
};

/** 막대에 마우스를 올리거나 Tab 으로 가면 설명을 띄운다. */
function listenToBars(root: HTMLElement, frameOf: () => Frame | null): void {
  const hide = (): void => {
    const frame = frameOf();
    if (frame) frame.balloon.hidden = true;
  };
  root.addEventListener('mousemove', (event) => {
    const frame = frameOf();
    if (!frame || !showBalloon(frame, event.target, event)) hide();
  });
  root.addEventListener('focusin', ({ target }) => {
    const frame = frameOf();
    if (frame) showBalloon(frame, target, null);
  });
  root.addEventListener('mouseleave', hide);
  root.addEventListener('focusout', hide);
}

/** 창 크기를 바꾸는 동안에는 기다렸다가 멈추면 한 번만 부른다. */
function listenToResize({ stops }: Tab, onSettled: () => void): void {
  let timer: number | undefined;
  const handleResize = (): void => {
    window.clearTimeout(timer);
    timer = window.setTimeout(onSettled, RESIZE_WAIT_MS);
  };
  window.addEventListener('resize', handleResize);
  stops.push(() => {
    window.clearTimeout(timer);
    window.removeEventListener('resize', handleResize);
  });
}

export function chartsPart(tab: Tab): Parts['charts'] {
  const root = need(tab.root, 'charts');
  const toggle = need(tab.root, 'charts-toggle');
  let isOpen = false;
  let frame: Frame | null = null;

  const draw = (): void => {
    root.hidden = !isOpen;
    toggle.setAttribute('aria-expanded', String(isOpen));
    toggle.textContent = isOpen ? '그래프 접기 ▴' : '그래프 보기 ▾';
    if (!isOpen) return;
    frame ??= addFrame(root);
    const { mode } = tab.state;
    [frame.dayTitle.textContent, frame.dayNote.textContent] = DAY_WORDS[mode];
    if (mode === 'year') drawYear(tab, frame);
    else drawMonth(tab, frame);
  };

  toggle.addEventListener('click', () => {
    isOpen = !isOpen;
    if (frame && !isOpen) frame.balloon.hidden = true;
    draw();
  });
  listenToBars(root, () => frame);
  listenToResize(tab, () => { if (isOpen) draw(); });
  return { draw };
}
