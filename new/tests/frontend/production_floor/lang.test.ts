import { readFileSync } from 'node:fs';
import { describe, expect, it, vi } from 'vitest';
import type { Words } from '../../../frontend/production_floor/lib/links';
import { need } from '../support/screen';
import type { Log } from './browser';
import { play, same, type Scene, type Step } from './home-screen';

const PAGES = 'tests/frontend/production_floor/pages';
const page = (name: string): string => readFileSync(`${PAGES}/${name}.html`, 'utf8').replace(/\r\n/g, '\n');
const TABLE = JSON.parse(readFileSync(`${PAGES}/words.json`, 'utf8')) as Record<string, string | string[]>;

const start = async (): Promise<void> => { (await import('../../../frontend/production_floor/common/lang')).startLang(); };
const lang = (): Required<Words> => (window as unknown as { FomsProdLang: Required<Words> }).FomsProdLang;
const area = (): HTMLElement => need(document, '[data-foms-prod-home], [data-foms-prod-sheet-page]');

let notes: Log = [];
/** 부품 하나만 옛것과 새것으로 돌린다. 시험이 `notes` 에 적은 것도 견준다. */
const alone = (name: string, steps: Step[], extra: Partial<Scene> = {}): Scene => ({
  page: name, steps, scripts: ['lang'], swap: { lang: start }, before: (log) => { notes = log; }, ...extra,
});
const note = (make: () => unknown): Step => () => { notes.push(['note', make()]); };
const add = (html: string): Step => () => { area().insertAdjacentHTML('beforeend', html); };
const lastAdded = (): string => area().lastElementChild?.outerHTML ?? '';

/** 셸처럼 화면을 갈아 끼우고 알린다. 영어 화면이면 표를 넣는다. */
function swapTo(html: string): void {
  document.body.innerHTML = html;
  document.querySelector('[data-foms-prod-words]')?.setAttribute('data-foms-prod-words', JSON.stringify(TABLE));
  document.dispatchEvent(new CustomEvent('foms:main-content-swapped'));
  document.dispatchEvent(new CustomEvent('foms:erp-shell-fragment-swapped'));
}
const AWAY = '<main><p>다른 화면</p></main>';
const swap = (html: string): Step => () => swapTo(html);

/** 표의 열쇠마다 자리를 여러 값으로 채운 글. */
function filledKeys(): string[] {
  const samples: Record<string, string[]> = {
    part: ['재단', '검수'], n: ['1', '12'], x: ['3'], md: ['12/4'], wd: ['금'], f: ['2'], day: ['내일 12/4 (금)', '12/6 (일)'], since: ['12/4부터'],
    nums: ['1 · 2'], hm: ['14:05'], parts: ['엣지(홍길동 작업 중) · 조립 2장', 'Edge · Asm'], name: ['홍길동 외 2명', '취소'], who: ['다른 사람', '김철수 외\u00a01'], list: ['[재단 완료 취소]'],
  };
  return Object.keys(TABLE).flatMap((key) => [0, 1].map((turn) => (
    key.replace(/\{(\w+)\}/g, (_all, slot: string) => { const all = samples[slot] ?? ['이영희', '재단 완료']; return all[turn % all.length] ?? ''; }))));
}

/** 모아 둔 화면에 있는 한글 조각 모두. */
function shownTexts(): string[] {
  const found = new Set<string>();
  for (const name of Object.keys(JSON.parse(readFileSync(`${PAGES}/scripts.json`, 'utf8')) as object)) {
    for (const piece of page(name).split(/<[^>]*>|"/)) if (/[가-힣]/.test(piece) && piece.length < 300) found.add(piece);
  }
  return Array.from(found);
}

describe('영어 화면의 글', () => {
  it('표의 열쇠와 화면에 있는 글을 옛것과 똑같이 바꾼다', async () => {
    const texts = [...filledKeys(), ...shownTexts(), '  재단 완료 ', '재단 완료했어요 · 내 공정에 담았어요', '홍길동 완료. 표에 없는 글이에요', '', 'W2400 × D620'];
    const seen = await same(alone('board-english', [note(() => texts.map((text) => lang().text(text)))]));
    const answers = seen.log.find(([kind]) => kind === 'note')?.[1] as string[];
    expect(texts.length).toBeGreaterThan(2400);
    expect(answers.filter((answer, index) => answer !== texts[index]).length).toBeGreaterThan(2000);
    expect(answers).toContain('  Cutting done ');
  }, 60000);

  it('이름 끝의 외 n명과 자리를 채우고, 사람이 적은 글에 표시를 단다', async () => {
    const seen = await same(alone('board-english', [
      note(() => [lang().on(), lang().name('홍길동 외 2명'), lang().name('김철수 외\u00a01'), lang().t('{n}장', { n: 1 }), lang().t('{n}장', { n: 2 }), lang().t('{n}장'), lang().t('없는 글 {a}', { a: 0 })]),
      note(() => lang().raw(document.createElement('b')).outerHTML),
    ]));
    expect(seen.log.filter(([kind]) => kind === 'note').map(([, value]) => value)).toEqual([
      [true, '홍길동 +2', '김철수 +1', '1 drawing', '2 drawings', '{n} drawings', '없는 글 0'], '<b translate="no"></b>']);
  });

  it('한글 화면이거나 표가 깨졌으면 받은 글 그대로 둔다', async () => {
    const texts = note(() => [lang().on(), lang().text('재단 완료'), lang().name('홍길동 외 2명'), lang().t('{n}장', { n: 3 }), lang().raw(document.createElement('b')).outerHTML]);
    const korean = await same(alone('board-lead', [texts, add('<p>재단 완료</p>'), note(lastAdded)], { page: 'board-cutter' }));
    expect(korean.log).toEqual([['note', [false, '재단 완료', '홍길동 외 2명', '3장', '<b></b>']], ['note', '<p>재단 완료</p>']]);
    const breakTable: Step = () => { need(document, '[data-foms-prod-words]').setAttribute('data-foms-prod-words', '{깨짐'); };
    const broken = await same(alone('board-english', [breakTable, texts]));
    expect(broken.log).toEqual(korean.log.slice(0, 1));
  });
});

describe('영어 화면에 새로 들어온 글', () => {
  it.each(['board-english', 'date-english', 'sheet-english-1'])('%s 에 스크립트가 그린 글과 읽기 글을 바꾼다', async (name) => {
    const change: Step = () => { const node = need(area(), '[data-new]'); node.setAttribute('title', '검수 완료'); (node.firstChild as Text).data = '조립 완료'; };
    const seen = await same(alone(name, [
      add('<p data-new aria-label="재단 완료">엣지 완료<b> 홍길동 </b></p>'), note(lastAdded), change, note(lastAdded),
    ]));
    expect(seen.log.map(([, value]) => value)).toEqual([
      '<p data-new="" aria-label="Cutting done">Edging done<b> 홍길동 </b></p>', '<p data-new="" aria-label="Cutting done" title="Inspection done">Assembly done<b> 홍길동 </b></p>']);
  });

  it('사람이 적은 글은 처음에도, 나중에 바뀌어도 그대로 둔다', async () => {
    const change: Step = () => { const node = need(area(), '[data-new] i'); node.textContent = '조립 완료'; node.setAttribute('title', '취소'); };
    const seen = await same(alone('board-english', [add('<p data-new translate="no" title="취소"><i>재단 완료</i></p>'), change, note(lastAdded)]));
    expect(seen.log.slice(-1)[0]).toEqual(['note', '<p data-new="" translate="no" title="취소"><i title="취소">조립 완료</i></p>']);
  });

  it('생산 몸통 밖의 글은 건드리지 않는다', async () => {
    const seen = await same(alone('board-english', [
      () => { need(document, '[data-foms-prod-words]').insertAdjacentHTML('beforeend', '<aside data-out>재단 완료</aside>'); document.body.insertAdjacentHTML('beforeend', '<nav>재단 완료</nav>'); },
      note(() => [document.querySelector('[data-out]')?.textContent, document.body.lastElementChild?.textContent]),
    ]));
    expect(seen.log.slice(-1)[0]).toEqual(['note', ['재단 완료', '재단 완료']]);
  });

  it('문서를 아직 읽는 중이면 다 읽은 뒤에 바꾼다', async () => {
    let state = 'loading';
    const seen = await same(alone('board-english', [
      add('<p>재단 완료</p>'), note(lastAdded), () => { state = 'complete'; document.dispatchEvent(new Event('DOMContentLoaded')); }, note(lastAdded),
    ], { before: (log) => { notes = log; state = 'loading'; vi.spyOn(document, 'readyState', 'get').mockImplementation(() => state as DocumentReadyState); } }));
    expect(seen.log.map(([, value]) => value)).toEqual(['<p>재단 완료</p>', '<p>Cutting done</p>']);
  });
});

describe('화면을 옮겨 다닐 때', () => {
  const NEW = '<p data-new>재단 완료</p>';
  const fresh = (name: string): string => page(name).replace(/<\/section>(?![\s\S]*<\/section>)/, `${NEW}</section>`);
  const shown = note(() => document.querySelector('[data-new]')?.textContent);
  /** 묶음은 화면이 바뀔 때마다 새로 실린다. */
  const reload: Step = async () => { vi.resetModules(); await start(); };

  it('떠났다가 다시 열면 알림이 온 바로 그때부터 다시 바꾼다', async () => {
    const seen = await same(alone('board-english', [swap(AWAY), () => { swapTo(fresh('date-english')); notes.push(['note', document.querySelector('[data-new]')?.textContent]); }, add('<p>엣지 완료</p>'), note(lastAdded)]));
    expect(seen.log.filter(([kind]) => kind === 'note').map(([, value]) => value)).toEqual(['Cutting done', '<p>Edging done</p>']);
  });

  it('새 묶음이 실리기 전과 뒤에 들어온 글을 하나도 빠뜨리지 않는다', async () => {
    const seen = await play('new', alone('board-english', [
      swap(fresh('date-english')), add('<p>엣지 완료</p>'), note(lastAdded), reload, add('<p>조립 완료</p>'), note(lastAdded), shown,
    ]));
    expect(seen.log.filter(([kind]) => kind === 'note').map(([, value]) => value)).toEqual(['<p>Edging done</p>', '<p>Assembly done</p>', 'Cutting done']);
  });

  it('한글 화면에서 시작해 영어 화면으로 가도 바꾸고, 돌아오면 그대로 둔다', async () => {
    const seen = await same(alone('board-cutter', [swap(fresh('board-english')), shown, swap(fresh('board-cutter')), shown]));
    expect(seen.log.filter(([kind]) => kind === 'note').map(([, value]) => value)).toEqual(['Cutting done', '재단 완료']);
  });

  it('몇 번을 옮겨도 하나만 지켜보고, 떠나면 놓는다', async () => {
    let watching = 0;
    const Real = window.MutationObserver;
    class Counted extends Real {
      override observe(...all: Parameters<MutationObserver['observe']>): void { watching += 1; super.observe(...all); }
      override disconnect(): void { watching -= 1; super.disconnect(); }
    }
    const watched = note(() => watching);
    const seen = await play('new', alone('board-english', [watched, swap(page('date-english')), reload, watched, swap(AWAY), watched, swap(page('board-english')), reload, watched],
      { before: (log) => { notes = log; vi.stubGlobal('MutationObserver', Counted); } }));
    expect(seen.log.filter(([kind]) => kind === 'note').map(([, value]) => value)).toEqual([1, 1, 0, 1]);
  });
});
