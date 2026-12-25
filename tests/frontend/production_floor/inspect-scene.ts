/** 검수 사진 시험에서 함께 쓰는 화면 준비와 누르기. */
import { vi } from 'vitest';
import { need } from '../support/screen';
import { cardOf, keyOf, press } from './board-parts-scene';
import type { Log } from './browser';
import { type Answer, type Scene, type Seen, type Step, click, ok, same, sentOf } from './home-screen';

const swap = {
  'inspect-upload': async () => { (await import('../../../frontend/production_floor/board/inspect-upload')).startInspectUpload(); },
  'inspect-photos': async () => { (await import('../../../frontend/production_floor/board/inspect-photos')).startInspectPhotos(); },
};

export const photo = (id: string, more: Record<string, unknown> = {}): Record<string, unknown> => (
  { id, url: `/files/${id}.jpg`, thumb: `/files/${id}-s.jpg`, mid: `/files/${id}-m.jpg`, by: '시험검수', at: '12/16 14:00', ...more });
export const listed = (...ids: string[]): Answer => ok({ photos: ids.map((id) => photo(id)) });
export const uploaded = (id: string): Answer => ok({ photo: photo(id) });

export const seed = (spot: string, more: Record<string, unknown>, state = 'need'): void => {
  const card = cardOf(spot);
  card.setAttribute('data-state', state);
  need(card, '[data-pp-insp]').setAttribute('data-pp-insp', JSON.stringify({ photos: [], made: false, can_add: true, admin: false, ...more }));
};
export const shownPhotos = (spot: string): string[] => (JSON.parse(need(cardOf(spot), '[data-pp-insp]').getAttribute('data-pp-insp') ?? '{}') as { photos: { id: string }[] })
  .photos.map(({ id }) => id);

/** 주문 1 의 도면 1 은 검수할 수 있는 카드로 만들어 둔다. */
function ready(log: Log): void {
  let turn = 0;
  vi.spyOn(URL, 'createObjectURL').mockImplementation(() => { turn += 1; return `blob:${turn}`; });
  vi.spyOn(URL, 'revokeObjectURL').mockImplementation((url) => { log.push(['revoke', url]); });
  vi.spyOn(console, 'warn').mockImplementation((...all: unknown[]) => { log.push(['warn', ...all.map(String)]); });
  // 영어로 보는 계정은 검수 담당이 아니라 사진 줄이 없다.
  if (!cardOf('1/1').querySelector('[data-pp-insp]')) need(cardOf('1/1'), '[data-pp-actbox]').insertAdjacentHTML('beforebegin', '<div class="pp-insp" data-pp-insp hidden></div>');
  seed('1/1', {});
  need(cardOf('1/1'), '[data-pp-actbox]').innerHTML = '<button type="button" class="pp-act" data-pp-act="done">검수 완료</button>';
}

export const scene = (more: Partial<Scene>): Scene => ({ page: 'board-inspector', swap, answers: [], steps: [], ...more, before: (log) => { ready(log); more.before?.(log); } });
export const inspected = (answers: Answer[], steps: Step[], more: Partial<Scene> = {}): Promise<Seen> => same(scene({ ...more, answers, steps }));

/** 사진을 고른다. `where` 는 올리기 창이나 확인 창이다. */
export const choose = (where: string, ...names: string[]): Step => () => {
  const input = need<HTMLInputElement>(document, `${where} [data-pp-insp-file="gal"]`);
  Object.defineProperty(input, 'files', { configurable: true, value: names.map((name) => new File(['x'], name, { type: 'image/jpeg' })) });
  input.dispatchEvent(new Event('change', { bubbles: true }));
};
export const UP = '[data-pp-insp-up]';
export const DEL = '[data-pp-insp-del]';
export const CONFIRM = '#foms-part-confirm-modal';
export const openUp = (spot: string): Step => click(`[data-key="${keyOf(spot)}"] [data-pp-insp-add]`);
export const save = click(`${UP} [data-pp-insp-save]`);
export const closeUp = click(`${UP} [data-pp-insp-close]`);
export const seePhoto = (spot: string, at = 0): Step => click(`[data-key="${keyOf(spot)}"] [data-pp-insp-see]`, at);
export const finishInspect = press('1/1', 'done');
export const textIn = (selector: string): string => document.querySelector(selector)?.textContent ?? '';
export const errorIn = (box: string): string => textIn(`${box} [data-pp-insp-err]`);

/** 보낸 요청을 `[방법, 주소, 본문]` 으로 준다. */
export const requests = (seen: Seen): [string, string, unknown][] => sentOf(seen) as [string, string, unknown][];
