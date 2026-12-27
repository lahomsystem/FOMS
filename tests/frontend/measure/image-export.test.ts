/** 실측 표를 그림으로 저장하는 새 코드가 옛 스크립트와 같은 그림 · 창 · 안내를 만드는지 본다.
 *
 * 똑같은 화면을 두 번 띄워 옛 파일과 새 코드로 한 번씩 저장하고, 찍힌 표의 HTML 과 나간 일을 견준다.
 */

import { readFileSync } from 'node:fs';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';

const OLD_FILES = ['manager-rows.js', 'image-export-table.js', 'image-save-sheet.js', 'image-export.js']
  .map((name) => readFileSync(`static/js/measurement/${name}`, 'utf8').replace(/\r\n/g, '\n'));
const PC = 'Mozilla/5.0 (Windows NT 10.0) Chrome/130';
const IPHONE = 'Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)';
const ANDROID = 'Mozilla/5.0 (Linux; Android 15) Chrome/130';
const KAKAO = 'Mozilla/5.0 (Linux; Android 15; wv) KAKAOTALK';

/** 화면을 띄우는 조건. 적지 않은 것은 PC 에서 다 잘되는 경우다. */
type Setting = {
  ua?: string;
  tablet?: boolean;
  /** 표가 화면에 보이나. 휴대폰에서는 숨어 있다. */
  shown?: boolean;
  rows?: string;
  /** 화면에 표가 없을 때 서버가 주는 답. */
  served?: { status: number; body: string };
  dates?: string;
  glanceDate?: string;
  /** 화면을 띄운 뒤 날짜 칸에 새로 고른 날짜. */
  chosen?: string;
  zoom?: number;
  size?: [number, number];
  blob?: Blob | null;
  canShare?: boolean;
  /** 보내기 창이 실패할 때의 오류 이름. */
  shareFails?: string;
  saveFails?: boolean;
  drawFails?: unknown;
  /** 그림 도구가 이미 실려 있나, 실으면 어떻게 되나. */
  library?: 'ready' | 'loads' | 'empty' | 'fails';
  measureFails?: boolean;
  button?: string;
  after?: (told: string[]) => Promise<void> | void;
};

const COLUMNS = ['detail', 'customer', 'orderer', 'address', 'phone', 'meas_time', 'product', 'manager'];

function row(name: string, manager: string, more = ''): string {
  return `<tr class="measurement-row" ${more}><td>v</td>
    <td>${name}<span class="erp-payment-badge-row">입금</span><i class="measurement-chevron"></i></td><td>나</td>
    <td class="measurement-address-cell">주소</td><td style="color: red">010</td>
    <td class="meas-time-cell" data-daypart="am" style="background-color: rgb(1, 2, 3)">오전</td>
    <td class="measurement-product-cell">장</td>
    <td class="manager-cell" data-bg="#abcdef" data-color="#123456">${manager}</td></tr>
    <tr class="measurement-detail-row"><td colspan="8">펼친 줄</td></tr>`;
}

const ROWS = row('가', '김') + '<tr class="measurement-manager-group-gap"><td></td></tr>' + row('나', ' 김 ')
  + '<tr class="measurement-gap-row"><td></td></tr>' + row('다', '-') + row('다둘', '') + row('라', 'LEE') + row('마', 'lee');

function tableHtml(rows: string): string {
  const cols = COLUMNS.map((key) => `<col data-col-key="${key}">`).join('');
  const heads = COLUMNS.map((key) => `<th data-col-key="${key}">${key}</th>`).join('');
  return `<div class="erp-measurement-table-col">
    <table id="t" class="measurement-table table table-sm table-hover align-middle"><colgroup>${cols}</colgroup>
    <thead><tr>${heads}</tr></thead><tbody>${rows}</tbody></table></div>`;
}

const wait = (ms = 0): Promise<void> => new Promise((done) => { setTimeout(done, ms); });

/** 화면을 띄우고 바깥으로 나가는 일을 가짜로 막는다. 일어난 일은 돌려주는 목록에 차례대로 적힌다. */
function openScreen(set: Setting): string[] {
  const told: string[] = [];
  const page = window as unknown as Record<string, unknown>;
  const onScreen = set.served ? '' : tableHtml(set.rows ?? ROWS);
  document.body.innerHTML = `${set.dates ?? '<input name="date" value="2030-01-05">'}
    <section data-meas-glance data-meas-glance-date="${set.glanceDate ?? ''}"></section>
    <button id="btn-export-image"><b>저장</b></button><button data-meas-export-image>휴대폰 저장</button>${onScreen}`;
  if (set.chosen) need<HTMLInputElement>(document, 'input[name="date"]').value = set.chosen;
  vi.spyOn(navigator, 'userAgent', 'get').mockReturnValue(set.ua ?? PC);
  vi.stubGlobal('alert', (text: string) => told.push(`안내 ${text}`));
  vi.spyOn(console, 'error').mockImplementation((...args: unknown[]) => { told.push(`오류 ${String(args[0])}`); });
  vi.spyOn(console, 'warn').mockImplementation((...args: unknown[]) => { told.push(`주의 ${String(args[0])}`); });
  vi.spyOn(URL, 'createObjectURL').mockReturnValue('blob:qa');
  vi.spyOn(HTMLAnchorElement.prototype, 'click').mockImplementation(function (this: HTMLAnchorElement) {
    told.push(`내려받기 ${this.download} ${this.href}`);
  });
  vi.spyOn(Element.prototype, 'getClientRects')
    .mockReturnValue((set.shown === false ? [] : [{}]) as unknown as DOMRectList);
  vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function (this: Element) {
    if (set.measureFails) throw new Error('시험');
    told.push(`잰 표 ${this.outerHTML}`);
    const [width, height] = set.size ?? [1520, 9000];
    return { width, height } as DOMRect;
  });
  vi.stubGlobal('fetch', (url: string, options: object) => {
    told.push(`요청 ${url} ${JSON.stringify(options)}`);
    return Promise.resolve(new Response(set.served?.body, { status: set.served?.status ?? 200 }));
  });
  for (const [name, value] of Object.entries({
    share: () => {
      told.push('보내기 창');
      return set.shareFails ? Promise.reject(Object.assign(new Error('시험'), { name: set.shareFails })) : Promise.resolve();
    },
    canShare: () => set.canShare ?? false,
  })) Object.defineProperty(navigator, name, { value, configurable: true });
  page.FomsTabletApp = set.tablet ? { app: '0.5.0' } : undefined;
  page.FomsSaveImage = {
    inTabletApp: () => set.tablet ?? false,
    fromBlob: (file: File, name: string) => {
      told.push(`앱 저장 ${file.name} ${name}`);
      return set.saveFails ? Promise.reject(new Error('시험')) : Promise.resolve();
    },
    fromCanvas: (_canvas: unknown, name: string) => { told.push(`PC 저장 ${name}`); return Promise.resolve(); },
  };
  page.fomsUiZoom = set.zoom ? () => set.zoom : undefined;
  page.fomsH2cOptions = set.zoom ? (options: object) => ({ ...options, zoomed: set.zoom }) : undefined;
  page.html2canvas = undefined;
  setLibrary(set, told, page);
  return told;
}

/** 그림 도구를 가짜로 둔다. 찍을 때 도구가 하듯 문서를 베껴 onclone 을 부른다. */
function setLibrary(set: Setting, told: string[], page: Record<string, unknown>): void {
  const draw = (target: Element, options: { onclone(doc: Document): void }): Promise<unknown> => {
    told.push(`찍기 ${target.outerHTML} ${JSON.stringify(options)} `);
    if (set.drawFails !== undefined) return Promise.reject(set.drawFails as Error);
    const copy = document.implementation.createHTMLDocument('');
    copy.body.innerHTML = document.body.innerHTML;
    Object.defineProperty(copy, 'defaultView', { value: { getComputedStyle: () => ({ backgroundColor: 'rgb(9, 8, 7)' }) } });
    options.onclone(copy);
    told.push(`찍힌 화면 ${copy.body.innerHTML}`);
    options.onclone(document.implementation.createHTMLDocument(''));
    const blob = set.blob === undefined ? new Blob(['png']) : set.blob;
    return Promise.resolve({ toBlob: (done: (made: Blob | null) => void, kind: string) => {
      told.push(`파일로 ${kind}`);
      done(blob);
    } });
  };
  const library = set.library ?? 'ready';
  if (library === 'ready') page.html2canvas = draw;
  const append = document.head.appendChild.bind(document.head);
  vi.spyOn(document.head, 'appendChild').mockImplementation(<T extends Node>(node: T): T => {
    if (!(node instanceof HTMLScriptElement)) return append(node) as T;
    told.push(`싣기 ${node.src} ${node.integrity} ${String(node.crossOrigin)} ${String(node.async)}`);
    setTimeout(() => {
      if (library === 'loads') page.html2canvas = draw;
      if (library === 'fails') node.onerror?.(new Event('error'));
      else node.onload?.(new Event('load'));
    });
    return node;
  });
}

async function runWith(kind: 'old' | 'new', set: Setting): Promise<string[]> {
  const page = window as unknown as Record<string, unknown>;
  const told = openScreen(set);
  if (kind === 'old') {
    for (const name of ['FomsMeasSaveSheet', 'FomsMeasExportTable', '__FOMS_MEAS_IMAGE_EXPORT_BOUND']) {
      Reflect.deleteProperty(page, name);
    }
    for (const code of OLD_FILES) (0, eval)(code);
  } else {
    vi.resetModules();
    const { initMeasurementImageExport } = await import('../../../frontend/measure/export/run');
    initMeasurementImageExport();
    initMeasurementImageExport();
  }
  const button = need<HTMLButtonElement>(document, set.button ?? '#btn-export-image');
  button.click();
  told.push(`누른 뒤 ${button.outerHTML}`);
  await wait(20);
  told.push(`끝난 화면 ${document.body.innerHTML} ${document.documentElement.className} ${document.head.innerHTML}`);
  await set.after?.(told);
  told.push(`마지막 ${document.body.innerHTML} ${document.documentElement.className}`,
    `초점 ${document.activeElement?.outerHTML ?? ''}`);
  document.querySelector<HTMLElement>('.foms-meas-save-sheet__close')?.click();
  return told;
}

/** 옛것과 새것으로 한 번씩 해 보고 같은지 본 뒤 새것의 기록을 돌려준다. */
async function same(set: Setting): Promise<string> {
  const before = await runWith('old', set);
  vi.restoreAllMocks();
  const after = await runWith('new', set);
  expect(after).toEqual(before);
  return after.join('\n');
}

afterEach(() => {
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
  document.body.replaceChildren();
});

const GLANCE = { button: '[data-meas-export-image]', shown: false, ua: ANDROID };
const press = (selector: string) => async (told: string[]): Promise<void> => {
  need<HTMLElement>(document, selector).click();
  told.push(`바로 뒤 ${document.body.innerHTML}`);
  need<HTMLElement>(document, selector).click();
  await wait(5);
};
const PRIMARY = '.foms-meas-save-sheet__btn--primary';
const SHARE = '.foms-meas-save-sheet__btn:not(.foms-meas-save-sheet__btn--primary)';

describe('PC 에서 저장', () => {
  it('번호 · 제목 · 담당자 틈을 넣은 표를 찍는다', async () => {
    const told = await same({});
    expect(told).toContain('2030년 1월 5일 실측 일정');
    expect(told).toContain('PC 저장 30-01-05 실측 일정.png');
    expect(told.split('찍힌 화면')[1]?.match(/measurement-export-assignee-gap/g)).toHaveLength(2);
  });

  it.each([1, 2.5, 4])('화면 배율 %s', async (ratio) => {
    vi.stubGlobal('devicePixelRatio', ratio);
    await same({ zoom: 0.8 });
  });

  it.each(['', '<input name="date" value="">', '<input name="date" value="글자">'])('날짜 칸 %s', async (dates) => {
    await same({ dates });
  });

  it.each(['', '<tr class="measurement-row"></tr>'])('줄이 비어도 멈추지 않는다 %s', async (rows) => {
    await same({ rows });
  });

  it.each(['loads', 'empty', 'fails'] as const)('그림 도구를 싣는다: %s', async (library) => {
    const again = async (): Promise<void> => {
      need<HTMLElement>(document, '#btn-export-image').click();
      await wait(20);
    };
    expect(await same({ library, after: again })).toContain('싣기 https://');
  });

  it.each([new Error('시험'), new Error(''), '글자'])('찍다가 터지면 알리고 단추를 되돌린다', async (drawFails) => {
    expect(await same({ drawFails })).toContain('안내 이미지 저장 중 오류가 발생했습니다.');
  });
});

describe('표가 없는 태블릿 가로 화면', () => {
  it.each([
    { status: 200, body: tableHtml(ROWS) }, { status: 200, body: tableHtml('') },
    { status: 200, body: '<p>표 없음</p>' }, { status: 500, body: tableHtml(ROWS) }])('서버 답 $status', async (served) => {
    expect(await same({ served, shown: false })).toContain('X-FOMS-PC-TABLE');
  });
});

describe('휴대폰에서 저장', () => {
  it.each([{ glanceDate: '2030-02-03' }, {}, { dates: '' }])('그린 날짜를 적는다 %s', async (more) => {
    await same({ ...GLANCE, ...more });
  });

  it.each([{ size: [1520, 90000] }, { size: [1520, 90000], zoom: 0.8 }, { size: [0, 0] }, { measureFails: true }] as
    Setting[])('표가 길면 작게 찍는다 %s', async (more) => {
    expect(await same({ ...GLANCE, ...more })).toContain('"scale"');
  });

  it('날짜 칸을 고르기만 했으면 화면을 그린 날짜를 적는다', async () => {
    const told = await same({ ...GLANCE, chosen: '2031-03-04' });
    expect(told).toContain('2030년 1월 5일 실측 일정');
  });

  it('찍을 줄이 없으면 알린다', async () => {
    expect(await same({ ...GLANCE, rows: '' })).toContain('안내 캡처할 실측 일정이 없습니다.');
  });

  it('그림을 만들지 못하면 알린다', async () => {
    expect(await same({ ...GLANCE, blob: null })).toContain('메모리가 부족해');
  });
});

describe('저장 창', () => {
  it.each([
    ['안드로이드', { ua: ANDROID }], ['아이폰', { ua: IPHONE }], ['아이폰 보내기', { ua: IPHONE, canShare: true }],
    ['카카오톡', { ua: KAKAO }], ['PC', { ua: PC }], ['공장 태블릿', { ua: KAKAO, tablet: true }],
    ['공장 태블릿 실패', { ua: KAKAO, tablet: true, saveFails: true }],
  ] as [string, Setting][])('저장을 두 번 눌러도 한 번만 한다: %s', async (_name, more) => {
    await same({ ...GLANCE, ...more, after: press(PRIMARY) });
  });

  it.each(['', 'AbortError', 'InvalidStateError', 'NotAllowedError', 'DataError'])('보내기 %s', async (shareFails) => {
    expect(await same({ ...GLANCE, canShare: true, shareFails, after: press(SHARE) })).toContain('보내기 창');
    await same({ ...GLANCE, ua: IPHONE, canShare: true, shareFails, after: press(PRIMARY) });
  });

  it.each([
    ['닫기 단추', () => { need<HTMLElement>(document, '.foms-meas-save-sheet__close').click(); }],
    ['바깥', () => { need<HTMLElement>(document, '.foms-meas-save-sheet').click(); }],
    ['Esc', () => { document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' })); }],
  ] as [string, () => void][])('%s 로 닫으면 누른 단추로 초점이 돌아온다', async (_name, close) => {
    const taken = vi.fn();
    const told = await same({ ...GLANCE, after: () => {
      const off = vi.spyOn(document, 'removeEventListener');
      close();
      taken(off.mock.calls.map(([kind]) => kind));
    } });
    expect(taken.mock.calls).toEqual([[['keydown']], [['keydown']]]);
    expect(told.split('마지막')[1]).not.toContain('foms-meas-save-sheet');
    expect(told.split('초점')[1]).toContain('data-meas-export-image');
  });

  it('안쪽이나 다른 글쇠로는 닫히지 않는다', async () => {
    const told = await same({ ...GLANCE, after: () => {
      need<HTMLElement>(document, '.foms-meas-save-sheet__card').click();
      document.dispatchEvent(new KeyboardEvent('keydown', { key: 'a' }));
    } });
    expect(told.split('마지막')[1]).toContain('foms-meas-save-sheet__card');
  });
});

it('저장 스크립트를 받지 못했어도 파일을 읽을 수 있고, 저장을 누르면 까닭을 알린다', async () => {
  const page = window as unknown as Record<string, unknown>;
  page.FomsSaveImage = undefined;
  page.FomsTabletApp = { app: '0.5.0' };
  vi.resetModules();
  const { open } = await import('../../../frontend/measure/export/save-sheet');
  open({ file: new File(['png'], '실측.png'), downloadName: '실측.png', returnFocus: null });
  need<HTMLElement>(document, PRIMARY).click();
  await vi.waitFor(() => { expect(document.body.textContent).toContain('이미지를 저장하지 못했습니다. 화면을 새로 고친 뒤 다시 눌러 주세요.'); });
  page.FomsTabletApp = undefined;
});
