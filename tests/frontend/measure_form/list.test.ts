/** 왼쪽 손님 목록과 맨 위 · 아래 단추가 옛 화면과 같이 움직이는지 견준다. 양식은 무엇을 시켰는지만 적는 가짜다. */

import { afterEach, beforeEach, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { runOldScript } from './support/old-form-f';

const asked = vi.hoisted((): unknown[][] => []);
const started = vi.hoisted((): AbortSignal[] => []);
const reasons = vi.hoisted((): boolean[] => []);
const note = vi.hoisted(() => (name: string) => (...given: unknown[]): void => { asked.push([name, ...given]); });
vi.mock('../../../frontend/measure_form/load', () => ({ load: note('load') }));
vi.mock('../../../frontend/measure_form/complete', () => ({ requestComplete: note('requestComplete') }));
vi.mock('../../../frontend/measure_form/tabs', () => ({ switchTab: note('switchTab') }));
vi.mock('../../../frontend/measure_form/send', () => ({ requestChannelPush: note('requestChannelPush'), offerAlimtalkReason: () => { reasons.push(true); },
  publishAgainWhenReady: () => { reasons.push(true); } }));
vi.mock('../../../frontend/measure_form/save', () => ({
  requestSave: note('requestSave'), requestDraft: note('requestDraft'),
}));
vi.mock('../../../frontend/measure_form/leave', () => ({ startSaving: () => { reasons.push(true); } }));
vi.mock('../../../frontend/measure_form/form-edits', () => ({ startEdits: (signal: AbortSignal) => { started.push(signal); } }));
vi.mock('../../../frontend/measure_form/form-clicks', () => ({ startClicks: (signal: AbortSignal) => { started.push(signal); } }));

const card = (id: string, more: string): string => `<article class="foms-tablet-measure-card" data-order-id="${id}" ${more}><b>카드</b></article>`;
const CARDS = [
  card('7', 'data-customer="홍길동" data-customer-name="홍길동" data-address="서울 가나구" data-measure-days="0" data-edit-url="/edit/7"'
    + ' data-phone=" 010-0000-0000 " data-nav-address="서울 가나구 1" data-stage-label="실측" data-stage-modifier="--measure"'),
  card('8', 'data-customer="김철수" data-address="부산 abc" data-measure-days="6" data-stage-label=" "'),
  card('9', 'data-customer="이영희" data-address="대구" data-measure-days="" data-customer-name="이영희" data-stage-label="접수"'),
  card('10', 'data-customer="홍abc" data-measure-days="7"'), card('11', 'data-measure-days="-1"'), card('12', 'data-measure-days="글자"'), card('', ''),
].join('');
const chips = ['all', 'today', 'week', 'undated', '모르는 묶음'].map((name) => `<button class="foms-tablet-measure-chip" data-measure-bucket="${name}"><i>${name}</i></button>`).join('');
const PAGE = `<div class="foms-tablet-measure-split"><aside class="foms-tablet-measure-list"><input data-foms-tablet-measure-search>${chips}${CARDS}
  <p data-foms-tablet-measure-filter-empty hidden></p></aside>
  <section class="foms-tablet-measure-detail"><header data-foms-tablet-measure-context hidden><b data-foms-tablet-measure-context-name></b>
  <i data-foms-tablet-measure-context-stage hidden></i><a data-foms-tablet-measure-context-call hidden></a><a data-foms-tablet-measure-context-nav hidden></a></header>
  <nav data-foms-tmf-tabs hidden><button data-foms-tmf-tab="calc"><i>계산기</i></button></nav><form data-foms-tmf></form>
  <footer data-foms-tablet-measure-actions hidden><button type="button" data-foms-tablet-measure-save></button><button type="button" data-foms-tablet-measure-complete></button>
  <button type="button" data-foms-tmf-draft></button><button type="button" data-foms-tmf-channel></button></footer></section></div>
  <div id="outside"><button data-foms-tablet-measure-save></button><input data-foms-tablet-measure-search>${card('99', '')}${chips}</div>`;

type Start = () => Promise<() => void>;
type Act = (log: (event: Event) => void) => void;
interface Given { act?: Act; page?: string; tablet?: boolean; ready?: boolean }

const startOld: Start = () => {
  const names = ['load', 'requestSave', 'requestDraft', 'requestComplete', 'requestChannelPush', 'switchTab'];
  Reflect.set(window, 'FomsTabletMeasureForm', Object.fromEntries(names.map((name) => [name, note(name)])));
  const stop = runOldScript('static/js/foms/tablet-measurement.js');
  return Promise.resolve(() => { stop(); });
};
const leave = (): void => {
  document.body.innerHTML = '';
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
};
const startNew: Start = async () => {
  vi.resetModules();
  await import('../../../frontend/measure_form/main');
  return leave;
};

function forgetOld(): void {
  for (const name of ['FomsTabletMeasureForm', '__FOMS_TABLET_MEASURE_BOUND']) Reflect.deleteProperty(window, name);
}

async function run(start: Start, { act, page = PAGE, tablet = true, ready = true }: Given): Promise<unknown> {
  asked.length = 0;
  forgetOld();
  document.body.innerHTML = page;
  document.body.style.setProperty('--foms-tablet-ui', ready ? 'ready' : '');
  vi.stubGlobal('matchMedia', (query: string) => { asked.push(['화면', query]); return { matches: tablet }; });
  const stop = await start();
  const prevented: boolean[] = [];
  const screens = [document.body.innerHTML];
  act?.((event) => { prevented.push(event.defaultPrevented); screens.push(document.body.innerHTML); });
  const result = structuredClone({ asked, prevented, screens: screens.map((screen) => screen.replace(' data-started="true"', '')) });
  stop();
  return result;
}

async function sameAsOld(given: Given = {}): Promise<string> {
  const before = await run(startOld, given);
  const after = await run(startNew, given);
  expect(after).toEqual(before);
  return JSON.stringify(after);
}

const clicks = (...selectors: string[]): Act => (log) => {
  for (const selector of selectors) {
    const event = new MouseEvent('click', { bubbles: true, cancelable: true });
    need(document, selector).dispatchEvent(event);
    log(event);
  }
};
const type = (selector: string, words: string[]): Act => (log) => {
  for (const word of words) {
    need<HTMLInputElement>(document, selector).value = word;
    const event = new Event('input', { bubbles: true });
    need(document, selector).dispatchEvent(event);
    log(event);
  }
};
const chip = (name: string): string => `.foms-tablet-measure-list [data-measure-bucket="${name}"] i`;
const LIST_CHIPS = ['today', 'week', 'undated', '모르는 묶음', 'all'].map(chip);

beforeEach(() => { started.length = 0; reasons.length = 0; });
afterEach(() => { leave(); forgetOld(); vi.unstubAllGlobals(); });

it('화면을 열면 첫 손님을 고른다', async () => {
  expect(await sameAsOld()).toContain('["load","7",{"editUrl":"/edit/7","customerName":"홍길동"}]');
  expect(await sameAsOld({ page: PAGE.replace('foms-tablet-measure-card"', 'foms-tablet-measure-card is-active"') })).not.toContain('load');
  await sameAsOld({ page: PAGE.replace(/data-order-id/g, 'data-nothing') });
});

it('손님을 누르면 이름 · 단계 · 전화 · 길 찾기를 채우고 없는 것은 감춘다', async () => {
  const cards = ['8', '9', '10', '', '7'].map((id) => `.foms-tablet-measure-card[data-order-id="${id}"] b`);
  const result = await sameAsOld({ act: clicks(...cards, '#outside .foms-tablet-measure-card') });
  expect(result).toContain('tel:01000000000');
  expect(result).not.toContain('"99",');
});

it('위쪽 막대가 없어도 주문은 연다', async () => {
  for (const name of ['context-name', 'context-stage', 'context-call', 'context-nav', 'actions', 'context']) {
    await sameAsOld({ page: PAGE.replace(`data-foms-tablet-measure-${name} `, '').replace(`data-foms-tablet-measure-${name}>`, '>') });
  }
});

it('탭과 아래쪽 단추는 제 일만 시킨다', async () => {
  const result = await sameAsOld({ act: clicks('[data-foms-tmf-tab] i', '[data-foms-tablet-measure-save]', '[data-foms-tablet-measure-complete]',
    '[data-foms-tmf-draft]', '[data-foms-tmf-channel]', '#outside [data-foms-tablet-measure-save]', '#outside') });
  for (const name of ['"switchTab","calc"', 'requestSave', 'requestComplete', 'requestDraft', 'requestChannelPush']) expect(result).toContain(name);
});

it('이름 · 주소 · 초성으로 찾는다', async () => {
  const words = ['홍', 'ㅎㄱㄷ', 'ㅎㄱ', ' 서울 ', 'ABC', 'ㅎa', 'ㄲ', '없는 손님', ''];
  await sameAsOld({ act: type('.foms-tablet-measure-list input', words) });
  await sameAsOld({ act: (log) => {
    need<HTMLInputElement>(document, '.foms-tablet-measure-list input').value = '없는 손님';
    type('#outside input', ['홍'])(log);
  } });
});

it('묶음 단추로 거르고 검색과 함께 쓴다', async () => {
  await sameAsOld({ act: (log) => {
    clicks(...LIST_CHIPS, chip('today'), '#outside .foms-tablet-measure-chip')(log);
    type('.foms-tablet-measure-list input', ['ㅎㄱㄷ', '김'])(log);
  } });
});

it('손님이 처음부터 없으면 거른 안내를 띄우지 않는다', async () => {
  await sameAsOld({ page: PAGE.replace(/data-order-id/g, 'data-nothing'), act: clicks(...LIST_CHIPS) });
});

const keys = (log: (event: Event) => void): void => {
  for (const given of [{ key: 's', ctrlKey: true }, { key: 'S', metaKey: true }, { key: 's' }, { key: 'a', ctrlKey: true }]) {
    const event = new KeyboardEvent('keydown', { ...given, bubbles: true, cancelable: true });
    need(document, 'form, footer').dispatchEvent(event);
    log(event);
  }
};

it('양식이 열려 있으면 Ctrl+S 로 저장한다', async () => {
  expect(await sameAsOld({ act: keys })).toContain('requestSave');
  expect(await sameAsOld({ act: keys, page: PAGE.replace('data-foms-tmf>', '>') })).not.toContain('requestSave');
});

it('다른 스크립트가 누른 키를 가로막아도 Ctrl+S 는 먼저 듣는다', async () => {
  expect(await sameAsOld({ act: (log) => {
    need(document, 'form').addEventListener('keydown', (event) => { event.stopPropagation(); });
    keys(log);
  } })).toContain('requestSave');
});

it('태블릿 가로가 아니거나 태블릿 CSS 가 없으면 아무 일도 하지 않는다', async () => {
  const act: Act = (log) => {
    clicks('.foms-tablet-measure-card', chip('today'), '[data-foms-tablet-measure-save]')(log);
    type('.foms-tablet-measure-list input', ['없는 손님'])(log);
    keys(log);
  };
  for (const screen of [{ tablet: false }, { ready: false }]) {
    const result = await sameAsOld({ act, ...screen });
    expect(result).not.toContain('load');
    expect(result).not.toContain('requestSave');
  }
});

it('화면을 떠나면 모든 듣기를 거두고, 다시 오면 첫 손님을 다시 고른다', async () => {
  await run(startNew, {});
  expect(started.map((signal) => signal.aborted)).toEqual([true, true]);
  expect(reasons).toEqual([true, true, true]);
  document.body.innerHTML = PAGE;
  asked.length = 0;
  clicks('[data-foms-tablet-measure-save]', '.foms-tablet-measure-card', chip('today'))(() => {});
  keys(() => {});
  type('.foms-tablet-measure-list input', ['없는 손님'])(() => {});
  expect(asked).toEqual([]);
  expect(document.querySelectorAll('.is-filtered-out')).toHaveLength(0);
  expect(JSON.stringify(await run(startNew, {}))).toContain('["load","7"');
});
