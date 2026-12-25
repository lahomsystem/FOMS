/** 기간 제한과 사진 크게 보기가 옛 화면과 똑같이 움직이는지 본다. */
import { readFileSync } from 'node:fs';
import { beforeEach, expect, test, vi } from 'vitest';
import { startPeriod } from '../../../frontend/measure/board/period';
import { startPhotoViewer } from '../../../frontend/measure/board/photo-viewer';

const globals = window as unknown as Record<string, unknown>;
const oldPage = readFileSync('templates/measurement/partials/dashboard_scripts.html', 'utf8').replace(/\r\n/g, '\n');
const oldBlocks = /<script>([\s\S]*?)<\/script>/.exec(oldPage)?.[1] ?? '';
/** 스크립트를 싣는 첫 덩어리는 주소가 서버 글이라 여기서 돌리지 않는다. */
const oldScript = oldBlocks.slice(oldBlocks.indexOf('(function () {\n    function focusRequested'));

type Kind = '새' | '옛';

function start(kind: Kind): void {
  if (kind === '새') {
    startPeriod(document.body);
    startPhotoViewer(document.body);
    return;
  }
  globals.__fomsMeasurementFocusBound = true;
  globals.__fomsMeasurementRangeCapBound = true;
  (0, eval)(oldScript);
  const open = globals.openDrawingGatewayImageViewer as (group: string, index: number) => void;
  document.querySelectorAll<HTMLElement>('[data-meas-photo]').forEach((photo) => {
    photo.addEventListener('click', () => open(photo.dataset.groupKey ?? '', Number(photo.dataset.index)));
  });
}

beforeEach(() => {
  document.body.replaceWith(document.createElement('body'));
});

function periodResult(kind: Kind, from: string, to: string, next: string | null, days: string): (string | null)[] {
  document.body.innerHTML = `<input id="measurement-date-from" value="${from}" ${days}>
    <input id="measurement-date-to" value="${to}" max="2020-01-01">`;
  start(kind);
  const [start_, end] = [...document.querySelectorAll('input')] as [HTMLInputElement, HTMLInputElement];
  const seen = [end.value, end.getAttribute('max')];
  if (next !== null) {
    start_.value = next;
    start_.dispatchEvent(new Event('change'));
    seen.push(end.value, end.getAttribute('max'));
  }
  return seen;
}

const DAYS = 'data-range-max-days="92"';

test.each([
  ['2030-01-31', '2030-12-31', null, DAYS, ['2030-05-03', '2030-05-03']],
  ['2030-01-31', '2030-05-03', null, DAYS, ['2030-05-03', '2030-05-03']],
  ['2030-01-31', '', null, DAYS, ['', '2030-05-03']],
  ['', '2030-12-31', null, DAYS, ['2030-12-31', null]],
  ['', '2030-12-31', '2030-11-15', DAYS, ['2030-12-31', null, '2030-12-31', '2031-02-15']],
  ['2030-01-31', '2030-02-01', '', DAYS, ['2030-02-01', '2030-05-03', '2030-02-01', null]],
  ['언젠가', '2030-12-31', null, DAYS, ['2030-12-31', '2020-01-01']],
  ['2030-01-31', '2030-12-31', null, 'data-range-max-days="7"', ['2030-02-07', '2030-02-07']],
  ['2030-01-31', '2030-12-31', null, '', ['2030-05-03', '2030-05-03']],
])('기간 %s ~ %s, 바꾼 시작 %s', (from, to, next, days, wanted) => {
  expect(periodResult('옛', from, to, next, days)).toEqual(wanted);
  expect(periodResult('새', from, to, next, days)).toEqual(wanted);
});

test('기간 칸이 없는 화면에서는 아무 일도 하지 않는다', () => {
  expect(() => start('새')).not.toThrow();
});

const photo = (group: string, index: string, rest: string): string =>
  `<div data-meas-photo data-group-key="${group}" data-index="${index}" ${rest}><img alt=""></div>`;

const PHOTOS = photo('가', '0', 'data-view-url="/1" data-download-url="/d1" data-filename="앞.png" data-key="k1"')
  + photo('나', '0', 'data-view-url="/9"') + photo('가', '1', 'data-view-url="/2"')
  + photo('가', '2', 'data-view-url=""') + photo('다', '0', 'data-view-url=""');

test.each([
  [0, [[{ view_url: '/1', download_url: '/d1', filename: '앞.png', key: 'k1' },
    { view_url: '/2', download_url: '', filename: '이미지', key: '' }], 0]],
  [1, [[{ view_url: '/9', download_url: '', filename: '이미지', key: '' }], 0]],
  [2, [[{ view_url: '/1', download_url: '/d1', filename: '앞.png', key: 'k1' },
    { view_url: '/2', download_url: '', filename: '이미지', key: '' }], 1]],
  [4, null],
])('사진 %i 을 누르면 같은 제품 사진만 연다', (at, wanted) => {
  for (const kind of ['옛', '새'] as const) {
    document.body.replaceWith(document.createElement('body'));
    document.body.innerHTML = PHOTOS;
    const open = vi.fn();
    globals.GlobalImageViewer = { open };
    start(kind);
    document.querySelectorAll('img')[at]?.click();
    expect(open.mock.calls, kind).toEqual(wanted ? [wanted] : []);
  }
});
