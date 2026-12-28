import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import { startImageExport } from '../../../../frontend/ship_board/image-export/export';
import type { Server } from '../../support/server';
import { page } from '../../support/server';
import { bothWays } from '../../support/shipment-both-ways';
import { board, group, items, loadChips, productLines, row, specLines, summary, table } from './board-table';

interface Shot {
  /** 찍는 순간의 표와 그 바깥 상자. */
  picture: string;
  options: unknown;
  /** 찍는 동안의 단추. */
  button: string;
  notice: boolean;
}

interface Result {
  shots: Shot[];
  saved: unknown[];
  alerts: string[];
  loaded: number;
  requests: unknown[];
  html: string;
}

interface Setting {
  markup: string;
  answers?: (server: Server) => void;
  /** 찍기 바로 전에 창에 둘 것. */
  onWindow?: Record<string, unknown>;
  clicks?: number;
  /** 다 끝난 뒤 한 번 더 누른다. */
  again?: boolean;
  /** 화면을 다 켠 뒤 누르기 전에 할 일. */
  before?: (root: HTMLElement) => void;
}

const PICTURE = { width: 10, height: 10 };

beforeEach(() => {
  vi.useFakeTimers({ toFake: ['Date'], now: new Date(2026, 0, 5, 9) });
  vi.spyOn(console, 'error').mockImplementation(() => undefined);
  // 시험 문서는 자리를 재지 않는다. hidden 안에 든 것만 안 보이는 것으로 친다.
  Object.defineProperty(HTMLElement.prototype, 'offsetParent', {
    configurable: true,
    get(this: HTMLElement) { return this.closest('[hidden]') ? null : document.body; }
  });
});

afterEach(() => {
  Reflect.deleteProperty(HTMLElement.prototype, 'offsetParent');
  vi.useRealTimers();
  vi.restoreAllMocks();
});

async function press(setting: Setting): Promise<{ before: Result; after: Result }> {
  const results: Omit<Result, 'requests' | 'html'>[] = [];
  const both = await bothWays({
    markup: setting.markup,
    oldScripts: ['static/js/shipment/image-export.js'],
    start: startImageExport,
    ...(setting.answers ? { answers: setting.answers } : {}),
    act: async (root) => {
      const now: Omit<Result, 'requests' | 'html'> = { shots: [], saved: [], alerts: [], loaded: 0 };
      results.push(now);
      const button = document.getElementById('btn-export-image') as HTMLButtonElement;
      const defaults = {
        alert: (text: string) => { now.alerts.push(text); },
        html2canvas: (element: HTMLElement, options: unknown) => {
          now.shots.push({
            picture: element.parentElement?.outerHTML ?? '',
            options,
            button: button.outerHTML,
            notice: document.querySelector('.foms-alpine-toast') !== null
          });
          return Promise.resolve(PICTURE);
        },
        FomsSaveImage: { fromCanvas: (...given: unknown[]) => { now.saved.push(given); return Promise.resolve(); } }
      };
      const kept = Object.entries({ ...defaults, ...setting.onWindow }).map(([name, value]) => {
        const was = Object.getOwnPropertyDescriptor(window, name);
        Object.defineProperty(window, name, { value, configurable: true, writable: true });
        return [name, was] as const;
      });
      const heard = (): void => { now.loaded += 1; };
      document.addEventListener('foms:ship-pc-table-loaded', heard);
      setting.before?.(root);
      for (let i = 0; i < (setting.clicks ?? 1); i += 1) button.dispatchEvent(new Event('click'));
      await vi.waitFor(() => { expect(button.disabled).toBe(false); });
      if (setting.again) {
        button.dispatchEvent(new Event('click'));
        await vi.waitFor(() => { expect(button.disabled).toBe(false); });
      }
      document.removeEventListener('foms:ship-pc-table-loaded', heard);
      for (const [name, was] of kept) {
        if (was) Object.defineProperty(window, name, was);
        else Reflect.deleteProperty(window, name);
      }
    }
  });
  const [old, now] = results;
  if (!old || !now) throw new Error('두 번 돌지 않았습니다.');
  return { before: { ...old, ...both.before }, after: { ...now, ...both.after } };
}

const twoItems = { product: productLines('붙박이장', '화장대'), spec: specLines('2400', '900'), load: loadChips([1], [1, 2]) };

const TABLES: Record<string, string> = {
  '한 품목': table(row()),
  '두 품목': table(row(twoItems)),
  '시공자가 품목마다 다름': table(row({ ...twoItems, workerAttrs: `${items('기사가', '기사나')} data-worker-bg-color="#fee"` })),
  '같은 시공자가 이어짐': table(row({
    product: productLines('가', '나', '다'), spec: specLines('1', '2', '3'), load: loadChips([1], [2], []),
    workerAttrs: items('기사가', '기사가', '기사나'), address: '<span class="shipment-address-text">시험로 1</span><span class="shipment-site-extra-static-text">엘리베이터 없음</span>'
  })),
  '끝의 두 품목이 같은 시공자': table(row({ product: productLines('가', '나', '다'), spec: specLines('1', '2', '3'), workerAttrs: items('기사나', '기사가', '기사가') })),
  '시공자가 없는 품목': table(row({ ...twoItems, workerAttrs: items('기사가', null) })),
  '상차 줄 수만 다름': table(row({ ...twoItems, load: loadChips([2]), workerAttrs: items('기사가', '기사나') })),
  '제품 줄 수가 다름': table(row({ ...twoItems, product: productLines('하나'), workerAttrs: items('기사가', '기사나') })),
  '규격 줄 수가 다름': table(row({ ...twoItems, spec: specLines('하나'), workerAttrs: items('기사가', '기사나') })),
  '품목 하나뿐인 시공자 목록': table(row({ workerAttrs: items('기사가') })),
  '읽지 못하는 시공자 목록': table(row({ ...twoItems, workerAttrs: `data-ship-img-items='[깨짐'` })),
  '시공자 색': table(row({ workerAttrs: 'data-worker-bg-color="#ffeecc" data-worker-text-color="#112233"' })),
  'AS 자재 있음': table(row({ attrs: 'data-as="1"', product: '<div class="shipment-as-material-line">경첩 2개\n손잡이</div><div class="bg-light-danger">문이 안 닫힘</div>' })),
  'AS 자재 없음': table(row({ attrs: 'data-as="1"', product: '<div class="bg-light-danger">문이 안 닫힘\n\n  다시 확인  </div>' })),
  'AS 상자 없음': table(row({ attrs: 'data-as="1"', product: '문이 안 닫힘' })),
  '상차 고르기 단추': table(row({ load: '<div class="shipment-load-line"><button data-load-pick data-load-val="2" aria-pressed="true">2</button><button data-load-pick data-load-val="1" aria-pressed="false">1</button></div>' })),
  '모르는 상차 공장': table(row({ load: loadChips([3, 2]) })),
  '고치는 중인 칸': table(row({
    time: '<select><option>오전</option><option selected>오후 2시</option></select><textarea>늦음</textarea>',
    drawing: '<div class="shipment-text-row"><span class="shipment-text-view">옛 이름</span><input value="새 이름"></div>',
    manager: '<div class="shipment-text-row"><span class="shipment-text-view">담당나</span></div>',
    address: '<span class="shipment-address-text"> 시험로  1 </span><div class="shipment-site-extra-row"><span class="site-extra-view">옛 글</span><input class="site-extra-input" value="새 글"></div><div class="shipment-site-extra-row"><span class="site-extra-view">보기만</span></div><div class="shipment-site-extra-row"></div>'
  })),
  '빈 칸': table(row({ customer: '', orderer: '', product: '', spec: '', load: '', address: '', time: '', drawing: '', workers: '', manager: '' })),
  '칸이 없는 줄': table('<tr class="shipment-row"><td>없음</td></tr>'),
  '시공팀 띠': table(
    group('<span class="shipment-grp-team"> 시공 1팀 </span><span class="shipment-grp-sum">12자</span><span class="shipment-grp-count">2건</span><span class="shipment-grp-other">AS 1</span><span class="shipment-grp-remain">잔여 3</span>'),
    row(), row({ customer: '<div>둘째</div>' }), group(''), row()
  ),
  '숨은 줄과 별도 시공 머리': table(row(), row({ attrs: 'hidden', customer: '<div>숨음</div>' }), group('<span class="shipment-grp-team">별도 시공</span>', 'hidden data-ship-sep-head'), group('<span class="shipment-grp-team">숨은 팀</span>', 'hidden')),
  '표가 통째로 숨음': `<div hidden>${table(group('<span class="shipment-grp-team">시공 1팀</span>'), row(), row())}</div>`,
  '상차 합계': summary('3') + table(row()),
  '상차 합계가 빔': summary(' ') + table(row()),
  '이름 없는 표': '<table class="shipment-table"><tbody>' + row() + '</tbody></table>'
};

describe('그림에 그린 표', () => {
  it.each(Object.entries(TABLES))('%s: 옛것과 글자까지 같다', async (_name, inner) => {
    const { before, after } = await press({ markup: board(inner) });
    expect(before.shots).toHaveLength(1);
    expect(after).toEqual(before);
  });

  it('제목의 날짜는 화면에서 고른 날이고, 파일 이름에도 쓴다', async () => {
    const { before, after } = await press({ markup: board(table(row())) });
    expect(after.saved).toEqual([[PICTURE, '시공일정_2026-12-16.png']]);
    expect(after).toEqual(before);
  });

  it.each(['', '<input name="date" value="">'])('고른 날이 없으면 오늘을 쓴다 (%s)', async (date) => {
    const { before, after } = await press({ markup: board(table(row()), date) });
    expect(after.saved).toEqual([[PICTURE, '시공일정_2026-01-05.png']]);
    expect(after).toEqual(before);
  });

  it('전체 검색 결과는 제목이 검색어이고 줄마다 날짜를 싣는다', async () => {
    const customer = '<div>시험고객</div><small>010-0000-0000</small><div data-ship-search-day><div>시공 12/31 (목)</div><div>시공 2027/1/3 (일)</div></div>';
    const found = table(row({ customer })).replace('<table ', '<table data-ship-search="시험" ');
    const { before, after } = await press({ markup: board(found) });
    expect(after.shots[0]?.picture).toContain("'시험' 검색 결과");
    expect(after.shots[0]?.picture).not.toContain('시공 일정');
    expect(after.shots[0]?.picture).toContain('시공 12/31 (목) · 시공 2027/1/3 (일)');
    expect(after.saved).toEqual([[PICTURE, '출고_검색결과.png']]);
    expect(after).toEqual(before);
  });
});

describe('찍는 동안', () => {
  it('단추를 잠그고 저장 중이라고 적었다가 되돌린다', async () => {
    const { before, after } = await press({ markup: board(table(row())) });
    expect(after.shots[0]?.button).toContain('저장 중...');
    expect(after.shots[0]?.notice).toBe(false);
    expect(after.html).toContain('이미지 저장</button>');
    expect(after).toEqual(before);
  });

  it('단추가 안 보이면 안내를 띄웠다가 지운다', async () => {
    const markup = board(table(row())).replace('<button id="btn-export-image">', '<button id="btn-export-image" hidden>');
    const { before, after } = await press({ markup });
    expect(after.shots[0]?.notice).toBe(true);
    expect(after.html).not.toContain('foms-alpine-toast');
    expect(after).toEqual(before);
  });

  it.each([1, 2.5, 4])('화면 배율 %s', async (devicePixelRatio) => {
    const { before, after } = await press({ markup: board(table(row())), onWindow: { devicePixelRatio } });
    expect(after.shots[0]?.options).toMatchObject({ scale: Math.min(3, Math.max(2, devicePixelRatio)) });
    expect(after).toEqual(before);
  });

  it('화면 크기를 바꾼 사람의 설정을 거친다', async () => {
    const fomsH2cOptions = (options: object): object => ({ ...options, zoomFixed: true });
    const { before, after } = await press({ markup: board(table(row())), onWindow: { fomsH2cOptions } });
    expect(after.shots[0]?.options).toMatchObject({ zoomFixed: true });
    expect(after).toEqual(before);
  });
});

describe('저장하지 못할 때', () => {
  it.each(['', table(), table('<tr><td>데이터가 없습니다</td></tr>'), table(group('<span class="shipment-grp-team">시공 1팀</span>'))])('시공이 없으면 알리고 끝낸다', async (inner) => {
    const { before, after } = await press({ markup: board(inner) });
    expect(after.alerts).toEqual(['캡처할 시공 일정이 없습니다.']);
    expect(after).toEqual(before);
  });

  it.each([new Error('기기 저장 실패'), '글자로 던짐', new Error('')])('까닭을 알리고 화면을 되돌린다 (%s)', async (reason) => {
    const FomsSaveImage = { fromCanvas: () => Promise.reject(reason) };
    const { before, after } = await press({ markup: board(table(row())), onWindow: { FomsSaveImage } });
    expect(after.alerts).toHaveLength(1);
    expect(after).toEqual(before);
  });

  it('찍다가 틀리면 붙였던 표를 떼어 낸다', async () => {
    const { before, after } = await press({ markup: board(table(row())), onWindow: { html2canvas: () => Promise.reject(new Error('못 찍음')) } });
    expect(after.alerts).toEqual(['이미지 저장 중 오류가 발생했습니다.\n못 찍음']);
    expect(after.html).not.toContain('-100000px');
    expect(after).toEqual(before);
  });

  it('저장 스크립트가 없으면 저장했다고 하지 않고 알린다', async () => {
    const { before, after } = await press({ markup: board(table(row())), onWindow: { FomsSaveImage: undefined } });
    expect(before.alerts).toHaveLength(1);
    expect(after.alerts).toEqual(['이미지 저장 중 오류가 발생했습니다.\n저장 스크립트를 불러오지 못했습니다']);
    expect({ ...after, alerts: [] }).toEqual({ ...before, alerts: [] });
  });
});

describe('휴대폰에서 표를 늦게 받을 때', () => {
  const SRC = '/erp/shipment?date=2026-12-16&ship_pc_table=1';
  const slot = `<div data-ship-pc-table-deferred data-ship-pc-table-src="${SRC}"></div>`;
  const answerWith = (body: string) => (server: Server): void => { server.on('GET /erp/shipment', () => () => new Response(body, { headers: { 'Content-Type': 'text/html' } })); };

  it('표만 받아 끼우고 알린 뒤 그림을 만든다', async () => {
    const { before, after } = await press({ markup: board(slot), answers: answerWith(`<main>${table(row(twoItems))}</main>`) });
    expect(after.requests).toHaveLength(1);
    expect(after.shots).toHaveLength(1);
    expect(after.loaded).toBe(1);
    expect(after.html).not.toContain('data-ship-pc-table-deferred');
    expect(after).toEqual(before);
  });

  it('잇따라 눌러도 한 번만 받는다', async () => {
    const { before, after } = await press({ markup: board(slot), answers: answerWith(table(row())), clicks: 2 });
    expect(after.requests).toHaveLength(1);
    expect(after).toEqual(before);
  });

  it.each([
    ['받지 못함', (server: Server): void => { server.on('GET /erp/shipment', () => page(500)); }],
    ['표가 없음', answerWith('<main>로그인</main>')],
    ['상자만 있음', answerWith('<div class="shipment-table-wrapper"></div>')]
  ])('%s: 까닭을 알리고 자리표를 남긴다', async (_name, answers) => {
    const { before, after } = await press({ markup: board(slot), answers });
    expect(after.alerts).toHaveLength(1);
    expect(after.html).toContain('data-ship-pc-table-deferred');
    expect(after).toEqual(before);
  });

  it('받지 못한 뒤 다시 누르면 다시 받는다', async () => {
    const answers = (server: Server): void => {
      server.on('GET /erp/shipment', () => (server.requests.length === 1 ? page(500) : () => new Response(table(row()))));
    };
    const { before, after } = await press({ markup: board(slot), answers, again: true });
    expect(after.requests).toHaveLength(2);
    expect(after.shots).toHaveLength(1);
    expect(after).toEqual(before);
  });

  it('받을 주소가 없으면 시공이 없다고 알린다', async () => {
    const { before, after } = await press({ markup: board('<div data-ship-pc-table-deferred></div>') });
    expect(after.alerts).toEqual(['캡처할 시공 일정이 없습니다.']);
    expect(after).toEqual(before);
  });
});

// 새 조각은 한 번 받은 그림 도구를 기억하므로 잘 받는 시험을 맨 뒤에 둔다.
describe('그림 도구를 처음 받을 때', () => {
  const asked: Record<string, string | boolean>[] = [];

  /** 문서 머리에 붙는 스크립트를 진짜로 받지 않고 끝난 것으로 한다. */
  function finish(how: 'load' | 'error', tool?: unknown): void {
    vi.spyOn(document.head, 'appendChild').mockImplementation((node) => {
      const script = node as unknown as HTMLScriptElement;
      asked.push({ src: script.src, integrity: script.integrity, crossOrigin: script.crossOrigin ?? '', async: script.async });
      queueMicrotask(() => {
        if (tool) Object.defineProperty(window, 'html2canvas', { value: tool, configurable: true, writable: true });
        (how === 'load' ? script.onload : script.onerror)?.call(script as never, new Event(how) as never);
      });
      return node;
    });
  }

  beforeEach(() => { asked.length = 0; });

  it.each([['error', 'html2canvas load failed'], ['load', 'html2canvas loaded but global missing']] as const)('%s: 받지 못하면 까닭을 알리고, 다시 누르면 다시 받는다', async (how, reason) => {
    const { before, after } = await press({ markup: board(table(row())), onWindow: { html2canvas: undefined }, before: () => { finish(how); } });
    expect(after.alerts).toEqual(['이미지 저장 중 오류가 발생했습니다.\n' + reason]);
    expect(after).toEqual(before);
    expect(asked).toHaveLength(2);
    expect(asked[1]).toEqual(asked[0]);
  });

  it('받은 뒤 그림을 만든다', async () => {
    const { before, after } = await press({
      markup: board(table(row())), onWindow: { html2canvas: undefined },
      before: () => { finish('load', () => Promise.resolve(PICTURE)); }
    });
    expect(after.saved).toHaveLength(1);
    expect(after).toEqual(before);
    expect(asked).toHaveLength(2);
  });
});
