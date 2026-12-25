/** 주문 상세의 첨부 창 · 크게 보기 · 사용자 정보가 옛 스크립트와 같은지 본다. */
import { afterEach, describe, expect, test, vi } from 'vitest';
import { clean, onlyNew, press, same, seen, type Page } from './d3a-both';

afterEach(() => {
  vi.useRealTimers();
  vi.restoreAllMocks();
  clean();
});

const DASHBOARD = '<div class="erp-dashboard" data-user-id="7" data-user-team="도면팀" data-user-name="홍길동" data-user-role="ADMIN" data-can-edit-erp="true"></div>';
const CONFIG = (team: string, stage = '') => `<div id="erp-dashboard-config" data-team-labels='${team}' data-stage-labels='${stage}'></div>`;
const WINDOW = `<div id="erpAttachmentsCategoryModal"><div id="erp-attachments-category-tabs"></div><div id="erp-attachments-category-gallery"></div></div>`;
const SHOWS_OLD = '<i data-attachments-show-superseded="1"></i>';

const picture = (id: number, more: object = {}) => ({
  id, filename: `사진"${id}".jpg`, file_type: 'image', category: 'measurement', view_url: `/api/orders/5/attachments/${id}/view`,
  download_url: `/d/${id}`, storage_key: `k/${id}.jpg`, ...more,
});
const LIST = [
  picture(1, { mid_url: '/mid/1' }), picture(2, { category: ' DRAWING ', is_superseded: true, thumbnail_view_url: '/t/2' }),
  picture(3, { category: 'drawing', drawing_final_rank: 2 }), picture(4, { category: 'drawing', drawing_final_rank: 1 }),
  picture(5, { category: 'drawing' }), { id: 6, filename: null, category: 'as', file_type: 'file' },
  { id: 7, filename: '영상.mp4', file_type: 'video', category: 'construction', view_url: '/v/7' }, { id: 8, category: '모름', file_type: 'video' },
  picture(9, { category: 'drawing', is_superseded: true }), picture(10, { view_url: '', download_url: '' }),
];
const ok = (attachments?: unknown[]) => ({ success: true, attachments });
const SERVER = {
  '/api/orders/5/attachments': ok(LIST), '/api/orders/5/attachments?include_superseded=1': ok(LIST),
  '/api/orders/6/attachments': ok(), '/api/orders/8/attachments': ok([picture(1, { category: 'production' })]),
};
const stopClock = () => vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'], now: new Date(2026, 2, 5) });
const names = (...all: string[]) => (page: Page) => all.map((name) => page.value(name));

describe('사용자 정보와 우리말 표', () => {
  const user = names('MY_ID', 'MY_TEAM', 'MY_NAME', 'MY_ROLE');

  test('로그인한 사람의 정보를 창에 건다', async () => {
    const { result } = await same(DASHBOARD, user);
    expect(result).toEqual(['7', '도면팀', '홍길동', 'ADMIN']);
    await same('<div class="erp-dashboard"></div>', user);
    await same('<div class="erp-dashboard" data-user-role=""></div>', user);
    await same('', user);
  });

  test('화면에 역할이 없으면 먼저 있던 역할을 둔다', async () => {
    const { result } = await same(DASHBOARD, (page) => {
      page.swap('<div class="erp-dashboard" data-user-id="8"></div>');
      return user(page);
    });
    expect(result).toEqual(['8', '', '', 'ADMIN']);
  });

  test('팀과 단계의 우리말 표를 읽고 깨진 표는 비운다', async () => {
    const read = (page: Page) => [
      page.value('TEAM_LABELS'), page.value('STAGE_LABELS'), page.value('CAN_EDIT_ERP'),
      ...['CS', '없는값', '', null].map((code) => page.call('label', page.value('TEAM_LABELS'), code)), page.call('label', {}, '', '없음'),
    ];
    const { result } = await same(DASHBOARD + CONFIG('{"CS":"상담팀"}', ' {"DRAWING":"도면"} '), read);
    expect(result).toEqual([{ CS: '상담팀' }, { DRAWING: '도면' }, true, '상담팀', '없는값', '-', '-', '없음']);
    for (const broken of ['{', '[1]', 'null', '3', '']) await same(CONFIG(broken, broken), read);
    await same(DASHBOARD.replace('"true"', '"false"'), read);
  });

  test('글을 화면에 그대로 보이게 바꾸고 날짜 뒤에 시간을 붙인다', async () => {
    const { result } = await same('', (page) => [
      ...['<b a="1">\'&', '', null, 0, 12].map((text) => page.call('escapeHtml', text)),
      ...[['2026-03-05', ' 09:00 '], ['2026-03-05', null], [' - ', '1'], [null, '1'], ['', '']].map((one) => page.call('formatScheduleDateTimeDisplay', ...one)),
    ]);
    expect(result).toContain('2026-03-05 09:00');
  });

  test('알림을 띄웠다가 흐려진 뒤 지운다', async () => {
    stopClock();
    const { shots } = await same('', (page, shot) => {
      page.call('showErpToast', '저장했습니다', 'success');
      page.call('showErpToast', null, 'error');
      page.call('showErpToast', '알림', '모름');
      page.call('showErpToast', '그냥');
      for (const wait of [0, 2199, 1, 239, 1]) {
        vi.advanceTimersByTime(wait);
        shot();
      }
    });
    expect(new Set(shots.map((one) => JSON.stringify(one))).size).toBe(3);
  });
});

test('여덟 구역의 화면이 부르는 이름을 모두 창에 건다', async () => {
  const wanted = [
    'fomsSyncErpDashboardUserGlobals', 'MY_ID', 'MY_TEAM', 'MY_NAME', 'MY_ROLE', 'escapeHtml', '__attachmentsCache', '__attachmentsCacheAt',
    '__orderDetailLoadGen', 'invalidateOrderDetailAttachments', 'selectAttachmentCategory', 'openAttachmentFromCategory', 'openAttachmentsPreview',
    'ERPGridBoundaryResize', 'openDrawingGatewayImageViewer', '__drawingGatewayImageGroups', 'openAttachmentPreviewModal',
  ];
  const { result } = await same(DASHBOARD, () => wanted.filter((name) => Reflect.get(window, name) === undefined));
  expect(result).toEqual([]);
});

describe('첨부 창', () => {
  const open = (id: number, category?: string) => (page: Page) => page.call('openAttachmentsPreview', id, category);

  test('종류별로 나눠 보여 주고 옛 도면은 뺀다', async () => {
    stopClock();
    const { html } = await same(WINDOW + SHOWS_OLD, open(5, 'drawing'), SERVER);
    expect(html).toContain('교체됨');
    for (const category of [undefined, 'as', 'construction', 'production', '모름']) await same(WINDOW, open(5, category), SERVER);
    await same(WINDOW, open(8), SERVER);
    await same(WINDOW, open(8, 'production'), SERVER);
    await same(WINDOW, open(8, 'as'), SERVER);
  });

  test('열려던 종류가 비면 첨부가 있는 종류를 연다', async () => {
    stopClock();
    const shown: unknown[] = [];
    for (const kinds of [['as', 'construction', 'measurement', 'drawing'], ['as', 'construction', 'measurement'], ['as', 'construction'], ['as']]) {
      const server = { '/api/orders/9/attachments': ok(kinds.map((category, id) => picture(id, { category }))) };
      const { html } = await same(WINDOW, open(9, 'production'), server);
      shown.push(html);
    }
    expect(new Set(shown).size).toBe(4);
  });

  test('첨부가 없거나 못 받으면 알리고 창은 안 연다', async () => {
    stopClock();
    const none = await same(WINDOW, open(6), SERVER);
    expect(none.html).toContain('첨부 파일이 없습니다.');
    const failed = await same(WINDOW, open(404), SERVER);
    expect(failed.html).toContain('첨부 파일을 불러올 수 없습니다.');
    await same(WINDOW, (page) => {
      Reflect.deleteProperty(window, 'bootstrap');
      return open(5)(page);
    }, SERVER);
    await same('', open(5), SERVER);
  });

  test('받아 둔 목록은 다시 받지 않고, 옛 도면도 보이는 화면에서는 늘 받는다', async () => {
    stopClock();
    const twice = async (page: Page) => {
      await page.call('openAttachmentsPreview', 5);
      await page.call('openAttachmentsPreview', 5, 'drawing');
      return [page.value('__attachmentsCache'), page.value('__attachmentsCacheAt')];
    };
    const requests = (all: unknown[]) => all.filter((one) => Array.isArray(one) && one[0] === '요청').length;
    expect(requests((await same(WINDOW, twice, SERVER)).seen)).toBe(1);
    expect(requests((await same(WINDOW + SHOWS_OLD, twice, SERVER)).seen)).toBe(2);
  });

  test('탭을 바꾸고 사진을 누르면 같은 무리만 크게 넘겨 본다', async () => {
    stopClock();
    await same(WINDOW + SHOWS_OLD, async (page, shot) => {
      await page.call('openAttachmentsPreview', 5);
      for (const tab of [0, 1, 2, 3]) {
        press('#erp-attachments-category-tabs button', tab);
        shot();
      }
      press('#erp-attachments-category-tabs button', 1);
      for (const at of [0, 2, 3, 4, 5, 9]) press('#erp-attachments-category-gallery [onclick]', at);
      for (const [category, at] of [['drawing', 99], ['production', 0], ['모름', 1], ['as', -1]]) page.call('openAttachmentFromCategory', category, at);
      page.call('selectAttachmentCategory', 'production');
      Reflect.deleteProperty(window, 'GlobalImageViewer');
      page.call('openAttachmentFromCategory', 'drawing', 0);
      document.getElementById('erp-attachments-category-tabs')?.remove();
      document.getElementById('erp-attachments-category-gallery')?.remove();
      page.call('selectAttachmentCategory', 'as');
    }, SERVER);
  });

  test('시공 화면이 제 목록을 걸어 두었으면 거기에 담는다', async () => {
    stopClock();
    const { result } = await same(WINDOW, async (page) => {
      Object.assign(window, { __attachmentsCache: { 8: [picture(3)] }, __attachmentsCacheAt: {} });
      page.swap(WINDOW);
      await page.call('openAttachmentsPreview', 8);
      await page.call('openAttachmentsPreview', 5);
      page.call('openAttachmentPreviewModal', 4, '/api/orders/5/attachments/4/view', '', '', 'image');
      page.call('invalidateOrderDetailAttachments', 8);
      return [Reflect.get(window, '__attachmentsCache'), Reflect.get(window, '__attachmentsCacheAt')];
    }, SERVER);
    expect(Object.keys((result as object[])[0] ?? {})).toEqual(['5']);
  });

  test('시공 화면을 다녀와도 이 창의 단추는 이 창의 것을 부른다', async () => {
    const page = await onlyNew(WINDOW, SERVER);
    const preview = page.value('openAttachmentsPreview') as (id: number) => Promise<void>;
    const other = () => seen.push('시공 화면');
    Object.assign(window, { selectAttachmentCategory: other, openAttachmentFromCategory: other, openAttachmentsPreview: other });
    page.swap(WINDOW);
    expect(page.value('openAttachmentsPreview')).toBe(other);
    await preview(5);
    press('#erp-attachments-category-tabs button', 1);
    press('#erp-attachments-category-gallery [onclick]');
    expect(seen).not.toContain('시공 화면');
    expect(seen[seen.length - 1]).toMatchObject(['크게 보기', [{ id: 4 }, { id: 3 }, { id: 5 }], 0]);
  });

  test('첨부를 바꾸면 받아 둔 것과 펼친 상세의 표시를 비운다', async () => {
    const box = '<div id="order-detail-content-5" data-loaded="1" data-shell-loaded="1" data-attach-phase="1" data-attach-error="1" data-item-count="2" data-keep="1"></div>';
    const step = (id: unknown) => (page: Page) => {
      for (const name of ['__attachmentsCache', '__attachmentsCacheAt', '__orderDetailLoadGen']) Object.assign(page.value(name) as object, { 5: 1, 6: 2 });
      page.call('invalidateOrderDetailAttachments', id);
      return names('__attachmentsCache', '__attachmentsCacheAt', '__orderDetailLoadGen')(page);
    };
    const { result, html } = await same(box, step(5));
    expect(result).toEqual([{ 6: 2 }, { 6: 2 }, { 6: 2 }]);
    expect(html).toContain('data-keep');
    await same(box, step(0));
    await same('', step(5));
    await same(box, (page) => {
      Object.assign(window, { invalidateOrderDetailRuntimeState: (...args: unknown[]) => seen.push(structuredClone(args)) });
      step(0)(page);
      return step(5)(page);
    });
  });
});

describe('크게 보기', () => {
  const VIEW = '/api/orders/5/attachments/3/view';

  test('받아 둔 사진이 여럿이면 누른 사진부터 함께 넘긴다', async () => {
    const open = (kept: unknown[], ...args: unknown[]) => (page: Page) => {
      Object.assign(page.value('__attachmentsCache') as object, { 5: kept });
      page.call('openAttachmentPreviewModal', ...args);
    };
    const kept = [picture(1), null, picture(2, { file_type: 'file', view_url: '/x/2.PNG?a=1' }), picture(3, { filename: '', storage_key: null, download_url: '' }), { id: 4, file_type: 'file', filename: 'a.pdf' }, { id: 5, file_type: '', filename: '사진.HEIC', view_url: '/x/5.heic' }];
    for (const id of [3, '2', 1, 99, 0, null]) await same('', open(kept, id, VIEW, '/d', '이름', 'IMAGE'));
    const last = await same('', open(kept, 3, VIEW, '/d', '이름', 'image'));
    expect(last.seen).toMatchObject([['크게 보기', [{}, {}, {}, {}], 2]]);
    for (const list of [[], [picture(1)], [picture(1), { id: 2 }]]) await same('', open(list, 1, VIEW, '/d', '이름', 'image'));
    await same('', open(kept, 3, VIEW, '/d', '이름', 'file'));
    await same('', open(kept, 3, '/files/3', '/d', '이름', 'image'));
    await same('', open(kept, 99, '/orders/5/none', '/d', '이름', 'image'));
    await same('', open(kept, undefined, undefined, undefined, undefined, undefined));
  });

  test('도면 묶음은 파일 이름표로 만든 주소로 연다', async () => {
    const groups = { a: [{ key: 'k/1.jpg', filename: '가.jpg', view_url: '/믿지/않는/주소' }, { key: '' }, null], b: [] };
    const step = (page: Page) => {
      Object.assign(page.value('__drawingGatewayImageGroups') as object, groups);
      for (const [name, at] of [['a', 1], ['a', undefined], ['b', 0], ['없음', 0]]) page.call('openDrawingGatewayImageViewer', name, at);
    };
    const { seen: opened } = await same('', step);
    expect(opened).toHaveLength(2);
    expect(JSON.stringify(opened)).not.toContain('믿지');
  });

  test('크게 보는 창이 없으면 알린다', async () => {
    const { seen: told } = await same('', (page) => {
      Reflect.deleteProperty(window, 'GlobalImageViewer');
      Object.assign(page.value('__drawingGatewayImageGroups') as object, { a: [{ key: 'k' }] });
      page.call('openDrawingGatewayImageViewer', 'a', 0);
      page.call('openAttachmentPreviewModal', 1, VIEW, '', '', 'image');
    });
    expect(told).toHaveLength(4);
  });

  test('작은 그림을 만들 수 있는 파일만 작은 주소를 준다', async () => {
    const keys = ['a/b.JPG', ' a/도면_png ', 'webp', 'a/thumb_1.jpg', 'a/pthumb720_1.jpg', 'a/sthumb320_1.jpg', 'a/sthumb640_1.jpg', 'a/b.pdf', 'a.jpg/b', 'a/b.heic', 'a/b_jpg.txt', 'a/', '', null];
    const { result } = await same('', (page) => keys.flatMap((key) => [undefined, 640, 320].map((size) => page.call('gatewaySmallUrl', key, size))));
    expect(result).toContain('/api/files/thumb/a/b.JPG?w=640');
  });
});
