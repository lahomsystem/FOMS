/** 크게 보기를 열고 [기록 쓰기]를 누르는 장면. 펜 스크립트 여덟을 옛것과 새것으로 바꿔 가며 돌린다. */
import { readFileSync } from 'node:fs';
import { vi } from 'vitest';
import { need } from '../support/screen';
import type { Answer, Log } from './browser';
import { type Scene, type Seen, type Step, click, ok, same } from './home-screen';
import { send } from './touch-scene';

const PAGES = JSON.parse(readFileSync('tests/frontend/production_floor/pages/scripts.json', 'utf8')) as Record<string, string[]>;
const PARTS = ['pen-live', 'pen-erase', 'pen-white', 'pen-ink', 'pen-touch', 'pen-mag', 'pen-mag-fwd'];
const SCRIPTS = [...PAGES['board-lead'] ?? [], ...PARTS, 'pen'];

/** 화면에 보이는 자리 [왼쪽, 위, 너비, 높이]. 쓰는 층은 기록 좌표의 반 크기다. */
const HOME: Record<string, number[]> = {
  viewer: [0, 0, 1280, 800], board: [100, 60, 739, 500], stage: [50, 60, 638, 600], pad: [700, 100, 512, 400], text: [600, 200, 200, 40] };
/** 획 요약을 모으지 않는 날. 요약을 보내는 요청이 답을 가로채지 않는다. */
const QUIET_DAY = new Date('2027-03-02T14:00:00+09:00');
let boxes = HOME;
let notes: Log = [];
/** 새 모듈을 돌리는 중이면 그 모듈. 옛것을 돌리는 동안에는 null 이다. */
let fresh: typeof import('../../../frontend/production_floor/pen/pen') | null = null;

export const setBox = (name: string, ...box: number[]): Step => () => { boxes = { ...boxes, [name]: box }; };
export const restart: Step = () => { fresh?.startPen(); };

function nameOf(node: Element): string {
  if (node.classList.contains('pp-ink')) return 'board';
  if (node.hasAttribute('data-pp-v-zoom')) return 'stage';
  if (node.hasAttribute('data-pp-mag-svg') || node.hasAttribute('data-pp-mag-box')) return 'pad';
  return node.hasAttribute('data-pp-ptext') ? 'text' : '';
}

function layOut(): void {
  const boxOf = (node: Element): number[] => boxes[nameOf(node)] ?? [0, 0, 0, 0];
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function box(this: Element) {
    const [left = 0, top = 0, width = 0, height = 0] = boxOf(this);
    return { left, top, width, height, right: left + width, bottom: top + height } as DOMRect;
  });
  const sized: [string, () => number[]][] = [['[data-pp-viewer]', () => boxes.viewer ?? []], ['[data-pp-mag-svg]', () => boxes.pad ?? []]];
  for (const [selector, box] of sized) {
    const node = need(document, selector);
    Object.defineProperty(node, 'clientWidth', { get: () => box()[2] ?? 0, configurable: true });
    Object.defineProperty(node, 'clientHeight', { get: () => box()[3] ?? 0, configurable: true });
  }
  const sizes = { naturalWidth: 2956, naturalHeight: 2000, complete: true, offsetLeft: 7, offsetTop: 8, offsetWidth: 739, offsetHeight: 500 };
  for (const [name, value] of Object.entries(sizes)) Object.defineProperty(need(document, '[data-pp-v-img]'), name, { value, configurable: true });
  Object.defineProperty(need(document, '[data-pp-pbar]'), 'offsetHeight', { value: 60, configurable: true });
}

/** 캔버스와, 보낼 파일을 만들 때 넣은 글을 적는다. */
function watchFiles(log: Log): void {
  const RealBlob = Blob;
  vi.stubGlobal('Blob', class extends RealBlob {
    constructor(parts: BlobPart[], options?: BlobPropertyBag) {
      super(parts, options);
      log.push(['Blob', parts.map(String), options?.type]);
    }
  });
  vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation(() => new Proxy({}, { get: () => () => undefined, set: () => true }) as never);
  vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation((done) => done(new RealBlob(['그림'], { type: 'image/png' })));
}

function allowPen(): void {
  const holder = need(document, '[data-foms-parts-config]');
  const cfg = JSON.parse(holder.getAttribute('data-foms-parts-config') ?? '{}') as object;
  holder.setAttribute('data-foms-parts-config', JSON.stringify({ ...cfg, pen: { can_write: true, first: true, on: true } }));
}

export interface PenScene extends Partial<Omit<Scene, 'steps'>> {
  /** 공용 전역을 더 바꾼다. 화면을 붙인 뒤, 스크립트가 돌기 전이다. */
  more?: (log: Log) => void;
}

/** 첫 장을 크게 보고 [기록 쓰기]를 누른 다음의 일. `answers` 의 첫 답은 저장된 기록이다. */
export function writing(steps: Step[], { more, ...scene }: PenScene = {}): Promise<Seen> {
  const skipped = Object.fromEntries(PARTS.map((name) => [name, () => Promise.resolve()]));
  const pen = async (): Promise<void> => {
    fresh = await import('../../../frontend/production_floor/pen/pen');
    fresh.startPen();
  };
  return same({
    page: 'board-lead', scripts: SCRIPTS, swap: { ...skipped, pen }, answers: [empty], ...scene,
    before: (log) => {
      [boxes, notes, fresh] = [HOME, log, null];
      vi.setSystemTime(QUIET_DAY);
      vi.stubGlobal('performance', { now: () => Date.now() - QUIET_DAY.getTime() });
      allowPen();
      layOut();
      watchFiles(log);
      Element.prototype.setPointerCapture = (id) => { log.push(['붙잡기', id]); };
      more?.(log);
    },
    steps: [click('[data-pp-open]'), click('[data-pp-pen-open]'), ...steps],
  });
}

// 서버 답과 직원이 하는 일

export const empty: Answer = ok({ note: null });
export const LINE = { type: 'pen', points: [100, 100, 300, 100, 500, 300], stroke: '#1c62d6', strokeWidth: 4 };
export const noted = (objects: unknown[] = [LINE], version = 7): Answer => ok({ note: { id: 3, version, by: '홍길동', at: '12.15 10:00', view_url: '/note/3.png', objects, base_w: 1478, base_h: 1000 } });

type Values = Record<string, unknown>;
const pointer = (selector: string, type: string, x: number, y: number, values: Values): Step => () => {
  send(need(document, selector), `pointer${type}`, {
    pointerId: 1, pointerType: 'pen', button: type === 'move' ? -1 : 0, buttons: type === 'up' ? 0 : 1, pressure: type === 'up' ? 0 : 0.5,
    width: 1, height: 1, clientX: x, clientY: y, timeStamp: Date.now(), ...values }, notes);
};
/** 도면에 닿은 펜. */
export const onBoard = (type: string, x: number, y: number, values: Values = {}): Step => pointer('[data-pp-ink]', type, x, y, values);
/** 돋보기 칸에 닿은 펜. */
export const onPad = (type: string, x: number, y: number, values: Values = {}): Step => pointer('[data-pp-mag-box]', type, x, y, values);
export const stroke = (on: typeof onBoard, ...points: [number, number][]): Step[] => {
  const [first = [0, 0], ...rest] = points;
  return [on('down', ...first), ...rest.map((point) => on('move', ...point)), on('up', 0, 0)];
};
export const act = (name: string): Step => click(`[data-pp-pen="${name}"]`);
export const tool = (name: string): Step => click(`[data-pp-tool="${name}"]`);
/** 쓰는 화면의 상태를 적는다. */
export const noteStep = (make: () => unknown): Step => () => { notes.push(['메모', make()]); };
export const memos = (seen: Seen): unknown[] => seen.log.filter(([kind]) => kind === '메모').map(([, value]) => value);
/** 크게 보기를 거치지 않고 바로 연다. 답이 오기 전에 이어서 누를 수 있다. */
export const startNow = (log: unknown[] = []): Step => () => {
  const page = { viewer: shown('[data-pp-viewer]'), img: shown('[data-pp-v-img]'), card: shown('[data-pp-card]'), done: (show: unknown) => { notes.push(['마침', show]); } };
  log.push(asked<{ start: (page: object) => boolean }>('FomsPen').start(page));
};
export const asked = <T>(name: string): T => Reflect.get(window, name) as T;
export const shown = (selector: string): HTMLElement => need(document, selector);
