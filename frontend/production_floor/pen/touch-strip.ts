/** 주소에 `?pendebug=1` 이 있을 때 쓰기 화면에 까만 띠를 띄우고 펜과 손의 마지막 사건을 적는다. 태블릿 화면을 사진 한 장 찍어 까닭을 읽는다. */

import { ask } from '../../shell/hub';
import { contact, editing, inking, rub, strongestPressure, threshold } from './touch-contact';
import { DEBUG } from './touch-strokes';

type Watched = PointerEvent | TouchEvent;

interface Row {
  event: Event;
  /** 바뀌는 숫자를 뺀 글. 같은 꼴이 잇따르면 한 줄로 센다. */
  key: string;
  text: string;
  why: string;
  times: number;
}

/** 단추가 눌린 채 온 펜 사건 한 묶음의 필압 폭. */
interface Press {
  low: number;
  high: number;
  count: number;
}

const ROWS = 8;
export const counts = { penOn: 0, penHover: 0, touchOk: 0, touchDrop: 0, cancel: 0, lost: 0 };

const rows: Row[] = [];
let judged: { event: Event; why: string } | null = null;
let press: Press | null = null;
let lastPress: Press | null = null;
let strip: HTMLElement | null = null;

const two = (value: number): string => value.toFixed(2);
const size = (width: number, height: number): string => `${Math.round(width)}×${Math.round(height)}`;

function pressureLine(): string {
  const shown = press ?? lastPress;
  const range = shown ? ` · 지난 묶음 ${two(shown.low)}~${two(shown.high)} (${shown.count})` : '';
  return `필압 최대 ${two(strongestPressure())} · 문턱 ${two(threshold(false))}/${two(threshold(true))}${range}`;
}

/** 쓸 때 늦어진 시간과 펜으로 찍은 수. 다른 파일이 세어 둔 것을 함께 적는다. */
function otherLines(): string[] {
  return ['FomsPenStat', 'FomsPenTapStat'].flatMap((name) => {
    try {
      const stat = ask<{ line: () => string }>(name);
      return stat ? [stat.line()] : [];
    } catch {
      return [];
    }
  });
}

function deviceLine(): string {
  const matches = (query: string): string => (window.matchMedia(query).matches ? 'Y' : 'n');
  return `[펜 진단] 손점 ${navigator.maxTouchPoints || 0} · hover ${matches('(any-hover: hover)')} · fine ${matches('(any-pointer: fine)')}`
    + ` · raw ${'onpointerrawupdate' in window ? 'Y' : 'n'} · dpr ${window.devicePixelRatio || 1}`;
}

function render(): void {
  if (!strip) return;
  const { penOn, penHover, touchOk, touchDrop, cancel, lost } = counts;
  strip.textContent = [
    deviceLine(),
    `펜 닿음 ${penOn} · 펜 뜸 ${penHover} · 손 받음 ${touchOk} · 버림 ${touchDrop} · 끊김 ${cancel} · 잡기 풀림 ${lost}`,
    pressureLine(),
    ...otherLines(),
    ...rows.map(({ text, times, why }) => text + (times > 1 ? ` ×${times}` : '') + (why ? ` — ${why}` : '')),
  ].join('\n');
}

function describe(event: Watched): string {
  if ('touches' in event) {
    const finger = event.changedTouches[0];
    return `${event.type} 손 ${event.touches.length} r${finger ? size(finger.radiusX, finger.radiusY) : '-×-'} id${finger?.identifier ?? '-'}`;
  }
  const state = !contact(event, inking()) ? '안 닿음' : rub(event) ? '지우개' : '닿음';
  return `${event.type} ${event.pointerType} b${event.buttons} p${two(event.pressure)} ${size(event.width, event.height)} id${event.pointerId} ${state}`;
}

/** 사건을 받거나 버린 까닭을 그 사건의 줄에 적는다. 줄이 아직 없으면 `note` 가 적는다. */
export function verdict(event: Event, why: string): void {
  if (!DEBUG) return;
  judged = { event, why };
  const last = rows[rows.length - 1];
  if (last?.event !== event) return;
  last.why = why;
  render();
}

export function note(event: Watched): void {
  if (!DEBUG) return;
  const text = describe(event);
  const why = judged?.event === event ? judged.why : '';
  const key = `${text.replace(/ (p|r)\S+| [-\d]+×\S+| id\S+| 손 \d+/g, '')}|${why}`;
  const last = rows[rows.length - 1];
  if (last?.key === key) {
    last.times += 1;
    last.event = event;
    last.text = text;
  } else {
    rows.push({ event, key, text, why, times: 1 });
    if (rows.length > ROWS) rows.shift();
  }
  render();
}

/** 뜬 채 그려진 묶음과 눌러 쓴 묶음을 가르려고 필압 폭을 잰다. */
export function measure({ type, buttons, pressure }: PointerEvent): void {
  if (!DEBUG) return;
  if (buttons & 1 && type !== 'pointerup') {
    press ??= { low: pressure, high: pressure, count: 0 };
    press.low = Math.min(press.low, pressure);
    press.high = Math.max(press.high, pressure);
    press.count += 1;
  } else if (press) {
    lastPress = press;
    press = null;
  }
}

function show(): void {
  if (!strip) {
    strip = document.createElement('div');
    strip.className = 'pp-pendbg';
    strip.setAttribute('data-pp-pendbg', '');
    strip.setAttribute('aria-hidden', 'true');
    document.body.appendChild(strip);
  }
  strip.hidden = !editing();
  render();
}

/** 쓰기 화면에서만 보이게 되풀이해 맞춘다. */
export function startStrip(): void {
  if (!DEBUG) return;
  for (const type of ['touchstart', 'touchmove', 'touchend', 'touchcancel'] as const) {
    document.addEventListener(type, (event) => { if (editing()) note(event); }, { capture: true, passive: true }); // perf-ok: 문서마다 한 번만 부른다
  }
  window.setInterval(show, 400); // perf-ok: 문서마다 한 번만 부른다
  show();
}
