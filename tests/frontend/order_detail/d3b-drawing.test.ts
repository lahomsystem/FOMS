import { afterEach, describe, expect, it, vi } from 'vitest';
import { asked, bodies, detailWith, drawingScreen as screen, type Page, Reply, same, type Server, settle } from './d3b-both';

const ID = 7;
const PAYLOAD = `/api/orders/${ID}/detail-payload`;
const SEND = `/api/orders/${ID}/request-revision`;
const THROUGH = `/api/orders/${ID}/drawing-gateway-upload`;
const COMPLETE = `/api/orders/${ID}/drawing-gateway/complete`;

const field = (id: string) => document.getElementById(id) as HTMLInputElement;
const photos = (count: number): File[] => Array.from({ length: count }, (_, i) => new File([`속 ${i}`], `사진${i}.jpg`, { type: i % 2 ? '' : 'image/jpeg' }));
const write = (note: string, files: File[] = []): void => {
  field('drawing-revision-note').value = note;
  Object.defineProperty(field('drawing-revision-files'), 'files', { value: files, configurable: true });
};

/** 사진 준비와 줄 세우기는 다른 스크립트가 맡는다. 줄은 하나씩 차례로 보낸다. */
const helpers = () => ({
  fomsGetUploadQueuePolicy: () => ({ uploadConcurrency: 2 }),
  fomsRunLimitedQueue: async (files: unknown[], limit: number, send: (one: unknown) => Promise<unknown>) => {
    const done: unknown[] = [limit];
    for (const one of files) done.push(await send(one));
    return done;
  },
});
const TWO = [{ key: 'k1', filename: '도면1.jpg', view_url: '/k1' }, { key: 'k2', filename: '도면2.jpg', view_url: '/k2' }];

const ask = (server: Server, files: File[], before: Record<string, unknown> = helpers(), config?: string) =>
  same(screen(config), async (page) => {
    page.call('openRevisionRequestModal', ID);
    write(' 색을 바꿔 주세요 ', files);
    await page.call('submitDrawingRevision');
  }, { server: { [SEND]: { success: true }, ...server }, before });

afterEach(() => { vi.restoreAllMocks(); });

describe('수정 요청 창', () => {
  it('열 때마다 적던 글을 비우고, 창을 열지 않았으면 보내지 않는다', async () => {
    const end = await same(screen(), async (page, shot) => {
      await page.call('submitDrawingRevision');
      shot();
      page.call('openRevisionRequestModal', ID);
    });
    expect(asked(end)).toEqual([]);
    expect(field('drawing-revision-note').value).toBe('');
    expect(end.seen).toContainEqual(['창 열기', 'erpDrawingRevisionModal']);
  });

  it('창을 연 뒤 화면을 갈아 끼워도 연 주문으로 보낸다', async () => {
    const end = await same(screen(), async (page) => {
      page.call('openRevisionRequestModal', ID);
      page.swap(screen());
      write('메모');
      await page.call('submitDrawingRevision');
    }, { server: { [SEND]: { success: true } } });
    expect(asked(end)).toEqual([SEND]);
  });

  it('메모와 도면 번호와 사진 수를 보내기 전에 본다', async () => {
    const end = await same(screen(), async (page) => {
      await page.call('loadOrderDetail', ID);
      page.call('openRevisionRequestModal', ID);
      write('  ', photos(21));
      await page.call('submitDrawingRevision');
      write('메모', photos(21));
      await page.call('submitDrawingRevision');
      field('drawing-revision-target-key').value = 'k2';
      await page.call('submitDrawingRevision');
      write('메모');
      await page.call('submitDrawingRevision');
    }, { server: { [PAYLOAD]: detailWith(TWO), [SEND]: { success: true, message: '보냈습니다' } } });
    for (const text of ['수정 요청 사항(메모)을 입력해주세요.', '수정할 도면 번호를 선택해주세요.', '참고 사진은 20개까지 올릴 수 있습니다. 사진을 줄여 주세요.', '보냈습니다']) expect(end.html).toContain(text);
    expect(bodies(end, SEND)).toEqual([{ note: '메모', files: [], target_drawing_key: 'k2', target_drawing_number: 2 }]);
    expect(end.seen.slice(-1)).toEqual([['새로고침']]);
  });

  it('사진은 스무 장까지 받고, 물음에 아니라고 하면 보내지 않는다', async () => {
    const twenty = await ask({}, photos(20), {});
    expect(asked(twenty)).toContain(SEND);
    const no = await same(screen(), async (page) => {
      vi.stubGlobal('confirm', () => false);
      page.call('openRevisionRequestModal', ID);
      write('메모');
      await page.call('submitDrawingRevision');
    });
    expect(asked(no)).toEqual([]);
  });

  it('서버가 거절하거나 넘어지면 알리고 새로고침하지 않는다', async () => {
    for (const given of [{ success: false, message: '권한 없음' }, new Reply('<html>'), new Error('끊김')]) {
      const end = await ask({ [SEND]: given }, []);
      expect(end.html).toMatch(/요청 실패: 권한 없음|오류가 발생했습니다/);
      expect(end.seen).not.toContainEqual(['새로고침']);
    }
  });

  it('칸이 빠진 화면에서도 옛것과 같다', async () => {
    const bare = '<div id="erpDrawingRevisionModal"><textarea id="drawing-revision-note"></textarea></div>';
    const end = await same(bare, async (page) => {
      page.call('openRevisionRequestModal', ID);
      field('drawing-revision-note').value = '메모';
      await page.call('submitDrawingRevision');
    }, { server: { [SEND]: { success: true } } });
    expect(asked(end)).toEqual([SEND]);
  });
});

describe('사진 올리기', () => {
  const batch = (urls: (string | undefined)[]) => ({ success: true, sessions: urls.map((url, i) => ({ client_id: String(i), key: `열쇠${i}`, upload_url: url })) });
  const done = { success: true, file: { key: '다 됨' } };

  it('저장소로 바로 올린다', async () => {
    const end = await ask({ '/api/upload/session/batch': batch(['/put0', '/put1']), '/put0': {}, '/put1': {}, [COMPLETE]: done }, photos(2));
    expect(asked(end)).toEqual(['/api/upload/session/batch', '/put0', COMPLETE, '/put1', COMPLETE, SEND]);
    expect(bodies(end, COMPLETE)).toEqual([{ key: '열쇠0', filename: '사진0.jpg' }, { key: '열쇠1', filename: '사진1.jpg' }]);
    expect(bodies(end, SEND)).toMatchObject([{ files: [2, { key: '다 됨' }, { key: '다 됨' }], target_drawing_key: null }]);
  });

  it('한꺼번에 받은 자리가 없으면 파일마다 따로 받는다', async () => {
    const forms = [new Error('끊김'), new Reply('<html>'), { success: false }, { ...batch(['/put0', '/put1']), success: false }, { success: true }, batch([undefined, '/put1']), { success: true, sessions: [{ key: 'x', upload_url: '/x' }] }];
    for (const given of forms) {
      const end = await ask({ '/api/upload/session/batch': given, '/api/upload/session': { key: '따로', upload_url: '/put' }, '/put': {}, '/put1': {}, [COMPLETE]: done }, photos(2));
      expect(asked(end)).toContain('/api/upload/session');
      expect(bodies(end, COMPLETE)[0]).toEqual({ key: '따로', filename: '사진0.jpg' });
    }
  });

  it('바로 못 올리면 서버를 거쳐 올린다', async () => {
    const forms: Server[] = [
      { '/api/upload/session': null }, { '/api/upload/session': { key: '자리 없음' } },
      { '/api/upload/session': { key: 'k', upload_url: '/put' }, '/put': new Reply('', 403) }, { '/api/upload/session': { key: 'k', upload_url: '/put' }, '/put': new Error('막힘') },
    ];
    for (const form of forms) {
      const end = await ask({ [THROUGH]: done, ...form }, photos(1));
      expect(asked(end).slice(-2)).toEqual([THROUGH, SEND]);
      expect(end.seen).toContainEqual(['요청', THROUGH, 'POST', undefined, [['file', '사진0.jpg']]]);
    }
  });

  it('올리다 실패하면 요청을 보내지 않는다', async () => {
    const forms: Server[] = [
      { '/api/upload/session/batch': batch(['/put0']), '/put0': {}, [COMPLETE]: { success: false, message: '꽉 참' } }, { '/api/upload/session/batch': batch(['/put0']), '/put0': {}, [COMPLETE]: { success: true } },
      { '/api/upload/session': new Error('끊김') }, { [THROUGH]: { success: false, message: '막힘' } }, { [THROUGH]: { success: false } }, { [THROUGH]: { success: true, file: null } },
    ];
    const said: string[] = [];
    for (const form of forms) {
      const end = await ask({ '/api/upload/session': null, ...form }, photos(1));
      expect(asked(end)).not.toContain(SEND);
      expect(end.html).toContain('오류가 발생했습니다.');
      said.push(String((end.seen.find((one) => Array.isArray(one) && one[0] === 'error') as unknown[])[1]));
    }
    expect(said[0]).toBe('Error: 사진0.jpg 완료 실패: 꽉 참');
    expect(said[4]).toBe('Error: 사진0.jpg 업로드 실패: 알 수 없는 오류');
  });

  it('바로 올리기를 껐거나 먼저 정한 값이 있으면 그대로 따른다', async () => {
    const config = (value: string) => `<div id="erp-dashboard-config" data-use-direct-upload="${value}"></div>`;
    const cases: [string, Record<string, unknown>, boolean][] = [
      [config('true'), {}, true], [config('false'), {}, false], [config('?'), {}, true], ['<div id="erp-dashboard-config"></div>', {}, true], ['', {}, true],
      [config('true'), { USE_DIRECT_UPLOAD: false }, false], [config('false'), { USE_DIRECT_UPLOAD: true }, true],
    ];
    for (const [html, before, direct] of cases) {
      const end = await ask({ [THROUGH]: done }, photos(1), { ...helpers(), ...before }, html);
      expect(end.direct).toBe(direct);
      expect(asked(end).includes('/api/upload/session/batch')).toBe(direct);
    }
  });

  it('사진을 줄이는 도우미가 있으면 그것이 준 파일을 올린다', async () => {
    const small = new File(['작게'], '작은 사진.jpg', { type: 'image/jpeg' });
    const prepare = (files: File[]) => Promise.resolve(files.map((_, i) => ({ clientId: `c${i}`, file: small })));
    const sessions = { success: true, sessions: [{ client_id: 'c0', key: 'k', upload_url: '/put' }] };
    const end = await ask({ '/api/upload/session/batch': sessions, '/put': {}, [COMPLETE]: done }, photos(1), { ...helpers(), fomsPrepareUploadFiles: prepare });
    expect(end.seen).toContainEqual(['요청', '/put', 'PUT', { 'Content-Type': 'image/jpeg' }, ['파일', '작은 사진.jpg', '작게']]);
  });

  it('줄 세우는 도우미만 있으면 셋씩, 그것이 없으면 사진 없이 보낸다', async () => {
    const { fomsRunLimitedQueue } = helpers();
    expect(bodies(await ask({ [THROUGH]: done }, photos(1), { fomsRunLimitedQueue }), SEND)).toMatchObject([{ files: [3, { key: '다 됨' }] }]);
    expect(bodies(await ask({}, photos(1), {}), SEND)).toMatchObject([{ files: [] }]);
  });

  it('올리는 동안 화면을 옮기거나 다른 주문의 창을 열어도 옛것과 같다', async () => {
    let finish: (value: unknown) => void = () => undefined;
    let waiting: Promise<unknown> = Promise.resolve();
    const during = (act: (page: Page) => void) => same(screen(), async (page) => {
      waiting = new Promise((resolve) => { finish = resolve; });
      page.call('openRevisionRequestModal', ID);
      write('메모', photos(1));
      const going = page.call('submitDrawingRevision');
      await settle();
      act(page);
      finish(done);
      await going;
    }, { server: { [THROUGH]: () => waiting, [SEND]: { success: true }, '/api/orders/8/request-revision': { success: true } }, before: { ...helpers(), USE_DIRECT_UPLOAD: false } });
    expect(asked(await during((page) => { page.swap(screen()); }))).toEqual([THROUGH, SEND]);
    expect(asked(await during((page) => { page.call('openRevisionRequestModal', 8); }))).toEqual([THROUGH, '/api/orders/8/request-revision']);
    expect(asked(await during((page) => { page.swap(screen()); page.call('openRevisionRequestModal', 8); }))).toEqual([THROUGH, '/api/orders/8/request-revision']);
  });
});
