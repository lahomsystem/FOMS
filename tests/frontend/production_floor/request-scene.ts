/** [도면 수정 요청] 창과 펜 기록 이름 단추 시험에서 함께 쓰는 화면 준비와 직원이 하는 일. */
import { vi } from 'vitest';
import { need } from '../support/screen';
import type { Log } from './browser';
import { type Scene, type Seen, type Step, click, fire, same, type as write } from './home-screen';

const swap = {
  'drawing-request': async () => { (await import('../../../frontend/production_floor/pen/request')).startRequest(); },
  'pen-owners': async () => { (await import('../../../frontend/production_floor/pen/owners')).startOwners(); },
};
/** 이 둘을 부르는 부품까지 새것으로 바꾼다. */
export const WITH_CALLERS = {
  ...swap,
  'parts-viewer': async () => { (await import('../../../frontend/production_floor/board/viewer')).startViewer(); },
  parts: async () => { (await import('../../../frontend/production_floor/board/parts')).startParts(); },
  'rq-image': async () => { (await import('../../../frontend/production_floor/actions/rq-image')).startRequestImage(); },
};

export const card = (spot: string): HTMLElement => {
  const [order, no] = spot.split('/');
  return need(document, `[data-pp-card][data-order-id="${order}"][data-no="${no}"]`);
};
export const mark = (spot: string): HTMLElement => need(card(spot), '[data-pp-req]');
export const box = (name: string): HTMLElement => need(document, `[data-pp-rq-${name}]`);
export const windowOpen = (): boolean => !need(document, '[data-pp-rq]').hidden;
export const errorText = (): string => (box('err').hidden ? '' : box('err').textContent);

export const view = (spot: string): Step => () => need(card(spot), '[data-pp-open]').click();
export const REQUEST = click('[data-pp-v-req]');
export const NOTE_REQUEST = click('[data-pp-note-req]');
export const SEND = click('[data-pp-rq-send]');
export const CLOSE = click('[data-pp-rq-close]');
export const pick = (no: number): Step => click(`[data-pp-rq-no="${no}"]`);
export const reason = (text: string): Step => write('[data-pp-rq-note]', text);
export const files = (...names: string[]): Step => () => {
  const input = box('file') as HTMLInputElement;
  Object.defineProperty(input, 'files', { configurable: true, value: names.map((name) => new File(['사진'], name, { type: 'image/png' })) });
  fire(() => input, () => new Event('change', { bubbles: true }))();
};

/** 줄이는 스크립트의 흉내. 부른 것을 적고, 이름 앞에 '작은'을 붙여 돌려준다. */
function shrinker(log: Log) {
  return function shrink(file: File, options: object): Promise<File> {
    log.push(['shrink', file.name, options]);
    return file.name.startsWith('깨진') ? Promise.reject(new Error('못 줄임')) : Promise.resolve(new File(['작'], `작은 ${file.name}`));
  };
}

/** 뒤 화면이 막혔는지는 화면 글에 나타나지 않으므로 누를 때마다 따로 적는다. */
const watchBehind = (log: Log, step: Step): Step => () => {
  const waited = step();
  const near = Array.from(need(document, '[data-pp-rq]').parentElement?.children ?? []) as HTMLElement[];
  log.push(['behind', near.map((node) => !!node.inert)]);
  return waited;
};

export type More = Partial<Scene> & { noShrink?: boolean };

export function request(steps: Step[], { noShrink, before, ...more }: More = {}): Promise<Seen> {
  let log: Log = [];
  const watched = steps.map((step): Step => () => watchBehind(log, step)());
  return same({
    page: 'board-lead', swap, answers: [], steps: watched, ...more,
    before: (now) => {
      log = now;
      let made = 0;
      // 오류 글은 엔진이 코드 조각을 넣어 지으므로 종류만 견준다.
      vi.spyOn(console, 'warn').mockImplementation((where, error: Error) => { now.push(['warn', where, error.name]); });
      vi.stubGlobal('URL', Object.assign(URL, { createObjectURL: (file: File) => { made += 1; return `blob:${made}/${file.name}`; } }));
      if (!noShrink) vi.stubGlobal('compressImageFile', shrinker(now));
      before?.(now);
    },
  });
}

export interface Written { owner?: number; id?: number | null; by?: string | null; at?: string | null; url?: string | null }

/** 17 은 이 화면을 보는 시험반장이다. */
export const MINE = 17;

/** 카드에 생산 기록을 적는다. 늦게 저장한 것부터 적는다. */
export function writeNotes(spot: string, ...notes: Written[]): void {
  const list = notes.map(({ owner = MINE, id = 50 + owner, by = `시험${owner}`, at = '12.16 10:00', url = `/note/${spot}/${owner}.png` }) => (
    { id, owner_id: owner, version: 1, by, at, view_url: url }));
  card(spot).setAttribute('data-notes', JSON.stringify(list));
}

/** 펜 설정을 바꾼다. */
export function setConfig(more: Record<string, unknown>): void {
  const holder = need(document, '[data-foms-parts-config]');
  const cfg = JSON.parse(holder.getAttribute('data-foms-parts-config') ?? '{}') as object;
  holder.setAttribute('data-foms-parts-config', JSON.stringify({ ...cfg, ...more }));
}
