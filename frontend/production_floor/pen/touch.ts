/**
 * 쓰는 화면에서 펜과 손을 가린다. 펜은 끝이 닿아 있을 때만 쓰고, 손가락은 도면을 움직이고 키운다.
 * 듣는 차례에 기대지 않도록 `down` · `move` · `refuse` 가 사건을 받을 때마다 그 자리에서 정한다.
 */

import { offer } from '../../shell/hub';
import type { PenTouch } from '../lib/pen-links';
import { contact, editing, inking } from './touch-contact';
import { counts, measure, note, startStrip, verdict } from './touch-strip';
import { open, shut, shutIfOf, take } from './touch-strokes';
import type { Touching } from './types';

export { rub } from './touch-contact';
export { LOG, drain } from './touch-strokes';

/** 펜 사건이 온 지 이만큼 안 됐으면, 그때 닿은 손은 글씨를 쓰는 손으로 본다. */
const NEAR_MS = 600;
/** 닿은 반지름이 이보다 크면 손바닥이나 손날이다. 손끝은 10 ~ 25px 이다. */
const PALM_R = 40;
const PALM = '손바닥(넓음)';

/** 펜 사건이 마지막으로 온 때. 떠 있을 때 온 것도 친다. */
let penAt = 0;
/** 화면에 있지만 아직 닿지 않은 펜. pointerdown 없이 닿으면 새 선을 연다. */
let pending: number | null = null;
/** 지금 닿은 손들을 받지 않는 까닭. 받으면 빈 글이다. 손을 다 뗄 때까지 이어진다. */
let refused = '';

function judgeDown(event: PointerEvent): 'ok' | 'no' {
  if (contact(event)) {
    pending = null;
    open(event);
    return 'ok';
  }
  pending = event.pointerId;
  verdict(event, '안 닿음 — 안 씀');
  return 'no';
}

function judgeMove(event: PointerEvent, active: Touching | null): 'ok' | 'end' | 'start' {
  if (event.pointerType === 'touch') return 'ok';
  const held = active?.id === event.pointerId;
  const on = contact(event, held);
  if (held && !on) {
    pending = event.pointerId;
    verdict(event, '떨어짐 — 선 끝');
    shut('lift');
    return 'end';
  }
  if (active || !on || pending !== event.pointerId) return 'ok';
  pending = null;
  verdict(event, '다시 닿음 — 새 선');
  open(event);
  return 'start';
}

const isWide = (fingers: TouchList): boolean => Array.from(fingers).some(({ radiusX, radiusY }) => Math.max(radiusX, radiusY) > PALM_R);

function whyRefuse({ touches, changedTouches }: TouchEvent): string {
  if (inking()) return '펜 쓰는 중';
  // 두 손가락이면 크기를 보지 않는다. 손끝도 반지름이 60px 넘게 잡히는 태블릿이 있다.
  if (touches.length < 2 && (isWide(changedTouches) || isWide(touches))) return PALM;
  return Date.now() - penAt < NEAR_MS ? '펜 가까움' : '';
}

function judgeTouch(event: TouchEvent): boolean {
  const { type, touches, changedTouches } = event;
  // 첫 손이 닿으면 새로 정한다. 앞 손을 떼는 것을 놓쳤어도 여기서 풀린다.
  if (type === 'touchstart' && touches.length <= changedTouches.length) refused = '';
  if (!editing()) {
    refused = '';
    return false;
  }
  if (!refused || (touches.length >= 2 && refused === PALM)) refused = whyRefuse(event);
  const why = refused;
  if (type === 'touchstart') counts[why ? 'touchDrop' : 'touchOk'] += changedTouches.length || 1;
  verdict(event, why ? `버림 ${why}` : '받음');
  if ((type === 'touchend' || type === 'touchcancel') && touches.length === 0) refused = '';
  return Boolean(why);
}

/** 묶음 밖에 내놓은 것. 태블릿 앱이 펜을 맡는 동안에는 앱 쪽 스크립트가 `down` 과 `move` 를 감싸 바꾸므로 쓸 때마다 여기서 찾는다. */
const gates: PenTouch = {
  down: judgeDown,
  move: judgeMove,
  /** 이 손 사건을 도면을 움직이는 손짓으로 받지 않을지. */
  refuse: (event) => Boolean(event?.type.startsWith('touch')) && judgeTouch(event as TouchEvent),
};

/** 펜이 닿은 사건으로 선을 시작해도 되는지. 'ok' 가 아니면 그 사건을 버린다. */
export const down = (event: PointerEvent): 'ok' | 'no' => gates.down(event);

/** `active` 는 쓰는 중인 선이다. 'end' 면 펜이 떨어졌으니 선을 끝내고, 'start' 면 pointerdown 없이 닿았으니 새 선을 연다. */
export const move = (event: PointerEvent, active: Touching | null): 'ok' | 'end' | 'start' => gates.move(event, active);

function countPointer(event: PointerEvent): void {
  const { type, pointerType } = event;
  if (pointerType === 'touch') return;
  if (type === 'pointercancel') counts.cancel += 1;
  // 펜을 뗀 뒤에는 늘 풀리므로 쓰는 중에 풀린 것만 센다.
  if (type === 'lostpointercapture' && inking()) counts.lost += 1;
  if (pointerType === 'pen' && (type === 'pointerdown' || type === 'pointermove')) counts[contact(event, inking()) ? 'penOn' : 'penHover'] += 1;
}

function onPointer(event: PointerEvent): void {
  if (!event.pointerType) return;
  if (event.pointerType === 'pen') {
    penAt = Date.now();
    measure(event);
    take(event);
  }
  if (event.type === 'pointerup' || event.type === 'pointercancel') {
    shutIfOf(event);
    if (pending === event.pointerId) pending = null;
  }
  if (!editing()) return;
  countPointer(event);
  if (event.pointerType !== 'touch' || event.type !== 'pointermove') note(event);
}

/** 손바닥을 오래 대고 있어도 길게 누르기 메뉴가 떠서 펜이 끊기지 않게 한다. */
function onMenu(event: Event): void {
  if (editing() && event.target instanceof Element && event.target.closest('[data-pp-viewer]')) event.preventDefault();
}

/** 문서에 한 번만 부른다. */
export function startTouch(): void {
  for (const type of ['pointerdown', 'pointermove', 'pointerup', 'pointercancel', 'lostpointercapture'] as const) {
    document.addEventListener(type, onPointer, true); // perf-ok: 문서마다 한 번만 부른다
  }
  document.addEventListener('contextmenu', onMenu, true); // perf-ok: 문서마다 한 번만 부른다
  startStrip();
  offer<PenTouch>('FomsPenTouch', gates);
}
