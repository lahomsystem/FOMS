/** 펜이 뜬 채 그려지거나 선 끝이 엉뚱한 데 붙는 까닭을 찾으려고 획마다 요약을 모은다. 보내는 일은 `drain` 을 부르는 쪽이 한다. */

import { between } from './distance';
import { P_KEEP, P_ON, contact, inking, strongestPressure, threshold } from './touch-contact';

export const DEBUG = /[?&]pendebug=1(?:&|$)/.test(window.location.search);
/** 이 기간에는 주소에 `pendebug=1` 이 없어도 요약을 모은다. */
const LOG_FROM = 1796828400000;
const LOG_UNTIL = 1798038000000;
export const LOG = DEBUG || (Date.now() >= LOG_FROM && Date.now() < LOG_UNTIL);

/** 펜 사건 하나. 필압은 1000 을 곱한 값이고, 마지막은 닿았으면 1 이다. */
type Sample = [time: number, pressure: number, buttons: number, x: number, y: number, on: number];

/** 쓰는 중인 획. */
interface Stroke {
  /** 획을 연 사건. 같은 사건을 두 번 세지 않는 데 쓴다. */
  event: PointerEvent;
  id: number;
  at: number;
  x: number;
  y: number;
  count: number;
  low: number;
  high: number;
  length: number;
  last: [x: number, y: number];
  first: Sample[];
  gap: number;
  distance: number;
  hovered: number;
  how: 'down' | 'late';
}

type End = 'lift' | 'up' | 'cancel' | 'again';

/** 서버가 읽는 이름이다. */
interface Summary {
  st: Stroke['how'];
  end: End;
  dur: number;
  n: number;
  plo: number;
  phi: number;
  len: number;
  gap: number;
  dist: number;
  hv: number;
  gon: number;
  gkeep: number;
  maxp: number;
  hd: number[];
  tl: number[];
}

export interface PenLog {
  dev: { dpr: number; w: number; h: number; tp: number; pon: number; pkeep: number };
  strokes: Summary[];
}

const log = {
  stroke: null as Stroke | null,
  /** 마지막 사건 9개. */
  recent: [] as Sample[],
  waiting: [] as Summary[],
  ended: null as [time: number, x: number, y: number] | null,
  /** 획 밖에서 단추가 눌린 채 온 사건의 수와 그 마지막 사건. */
  hovered: 0,
  hoverEvent: null as PointerEvent | null,
};

const thousandths = (value: number): number => Math.round(value * 1000);

function sample(event: PointerEvent): Sample {
  return [event.timeStamp || Date.now(), thousandths(event.pressure), event.buttons, event.clientX, event.clientY, contact(event, inking()) ? 1 : 0];
}

function addTo(stroke: Stroke, now: Sample): void {
  const [, pressure, , x, y] = now;
  stroke.count += 1;
  stroke.low = Math.min(stroke.low, pressure);
  stroke.high = Math.max(stroke.high, pressure);
  stroke.length += between(x, y, ...stroke.last);
  stroke.last = [x, y];
  if (stroke.first.length < 4) stroke.first.push(now);
}

/** 펜 사건마다 부른다. */
export function take(event: PointerEvent): void {
  if (!LOG || !['pointerdown', 'pointermove', 'pointerup'].includes(event.type)) return;
  const now = sample(event);
  log.recent.push(now);
  if (log.recent.length > 9) log.recent.shift();
  const { stroke } = log;
  if (stroke) {
    if (now[5] && stroke.event !== event) addTo(stroke, now);
  } else if (event.buttons & 1) {
    log.hovered += 1;
    log.hoverEvent = event;
  }
}

/** 새 선이 시작될 때 부른다. 늦게 닿은 펜은 한 사건으로 두 번 부르므로 한 번만 받는다. */
export function open(event: PointerEvent): void {
  if (!LOG || event.pointerType !== 'pen' || log.stroke?.event === event) return;
  if (log.stroke) shut('again');
  const now = sample(event);
  const [at, pressure, , x, y] = now;
  const { ended } = log;
  log.stroke = {
    event, id: event.pointerId, at, x, y, count: 1, low: pressure, high: pressure, length: 0, last: [x, y], first: [now],
    gap: ended ? Math.round(at - ended[0]) : -1,
    distance: ended ? Math.round(between(x, y, ended[1], ended[2])) : -1,
    // 이 사건이 바로 앞에서 뜬 것으로 세어졌으면 뺀다.
    hovered: log.hovered - (log.hoverEvent === event ? 1 : 0),
    how: event.type === 'pointerdown' ? 'down' : 'late',
  };
  log.hovered = 0;
}

const since = (samples: Sample[], at: number, fromX: number, fromY: number): number[] => samples.flatMap(([time, pressure, buttons, x, y, on]) => (
  [Math.round(time - at), pressure, buttons, Math.round(x - fromX), Math.round(y - fromY), on]));

/** 선이 끝날 때 부른다. 요약은 40개까지 두고 넘으면 오래된 것부터 버린다. */
export function shut(end: End): void {
  const { stroke, recent } = log;
  log.stroke = null;
  if (!stroke) return;
  const [time, , , x, y] = recent[recent.length - 1] ?? [stroke.at, 0, 0, stroke.x, stroke.y, 0];
  log.ended = [time, x, y];
  log.waiting.push({
    st: stroke.how, end, dur: Math.round(time - stroke.at), n: stroke.count, plo: stroke.low, phi: stroke.high, len: Math.round(stroke.length),
    gap: stroke.gap, dist: stroke.distance, hv: stroke.hovered,
    gon: thousandths(threshold(false)), gkeep: thousandths(threshold(true)), maxp: thousandths(strongestPressure()),
    hd: since(stroke.first, stroke.at, stroke.x, stroke.y), tl: since(recent.slice(-8), time, x, y),
  });
  if (log.waiting.length > 40) log.waiting.shift();
}

/** 펜을 떼었거나 끊겼으면 그 펜의 획을 닫는다. */
export function shutIfOf(event: PointerEvent): void {
  if (log.stroke?.id === event.pointerId) shut(event.type === 'pointerup' ? 'up' : 'cancel');
}

/** 쌓인 요약을 20개까지 꺼낸다. */
export function drain(): PenLog {
  return {
    dev: {
      dpr: window.devicePixelRatio || 1, w: window.innerWidth, h: window.innerHeight, tp: navigator.maxTouchPoints || 0,
      pon: thousandths(P_ON), pkeep: thousandths(P_KEEP),
    },
    strokes: log.waiting.splice(0, 20),
  };
}
