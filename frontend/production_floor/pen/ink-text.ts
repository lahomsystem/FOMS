/** 도면에 글을 놓는다. 누른 자리에 글 칸을 띄우고, 다 쓰면 기록에 넣는다. */
import { type Desk, full, paint } from './ink-board';
import { remember } from './ink-history';
import type { Touching } from './types';

const MAX_LETTERS = 40;
const FONT_SIZE = 38;

/** 누른 자리는 보이는 크기이고 CSS 위치는 화면 크기 배율을 곱하기 전 크기다. */
function uiZoom(): number {
  const zoom = Number(window.fomsUiZoom?.()) || 1;
  return zoom > 0 ? zoom : 1;
}

export function openText({ s, opts: { text } }: Desk, touching: Touching): void {
  if (!text) return;
  s.textAt = touching.at;
  text.value = '';
  text.hidden = false;
  text.style.left = `${Math.max(8, touching.x / uiZoom() - 12)}px`;
  text.style.top = `${Math.max(60, touching.y / uiZoom() - 20)}px`;
  text.style.color = s.color;
  text.focus();
}

export function commitText(desk: Desk): void {
  const { s, opts: { text } } = desk;
  if (!text || text.hidden) return;
  const written = text.value.trim().slice(0, MAX_LETTERS);
  const at = s.textAt;
  text.hidden = true;
  text.value = '';
  s.textAt = null;
  if (!written || !at || full(desk)) return;
  remember(s);
  s.objs.push({ type: 'text', x: at[0], y: at[1], text: written, fill: s.color, fontSize: FONT_SIZE });
  paint(desk);
}

export function dropText(desk: Desk): void {
  if (desk.opts.text) desk.opts.text.value = '';
  commitText(desk);
}
