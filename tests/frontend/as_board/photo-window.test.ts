import { describe, expect, it, vi } from 'vitest';

import { board, row, table } from './pieces';
import { choose } from './photo-events';
import { picture } from './records';
import { cut, expectSame, json, late, page, type Options } from './support';
import { PHOTOS } from './windows';

const LIST = 'GET /api/orders/7/attachments';
const OPEN = '.as-photos-btn';
const INPUT = '#as-modal-upload-input';
const button = '<button type="button" class="as-photos-btn"><i class="fas"></i></button>';
const screen = (): string => board(table(row({ timeline: button })) + PHOTOS);
const image = { id: 1, category: 'as', filename: 'a <1>.jpg', file_type: 'image', mid_url: '/m/1', thumbnail_view_url: '/t/1', view_url: '/v/1', download_url: '/d/1', can_delete: true };
const all = {
  success: true, attachments: [
    image, { id: 2, category: ' Drawing ', filename: '도면.jpg', file_type: 'IMAGE', thumbnail_view_url: '/t/2' }, { id: 3, category: 'construction', filename: '영상.mp4', file_type: 'video', view_url: '/v/3' },
    { id: 4, category: '모름', filename: '글.pdf' }, { category: 'as', filename: '번호 없음.jpg', file_type: 'image', can_delete: true }, { id: 6, category: 'measurement', file_type: 'image' },
  ],
};
const with_ = (answers: Options['answers'] = {}, more: Partial<Options> = {}): Options => ({ html: screen(), answers: { [LIST]: json(all), ...answers }, ...more });
/** 그린 단추의 onclick 이 부르는 이름을 바로 부른다. */
const call = (name: string, ...values: unknown[]): unknown => (window as unknown as Record<string, (...values: unknown[]) => unknown>)[name]?.(...values);
const refusals = [
  ['까닭 있는 거절', json({ success: false, message: '권한이 없습니다.' }, 403)], ['까닭 없는 거절', json({ success: false })],
  ['로그인 화면', page(200)], ['끊김', cut],
] as const;

describe('사진 창 열기', () => {
  it('갈래마다 사진을 보여 준다', async () => {
    const { screens } = await expectSame(with_({ [LIST]: late(300, json(all)) }), async ({ press, keep, pass, settle }) => {
      await press(`${OPEN} i`);
      keep();
      await pass(300);
      for (const category of ['measurement', 'drawing', 'construction', 'production', 'as', '모름', null]) {
        call('selectAttachmentCategoryAs', category);
        await settle();
        keep();
      }
    });
    expect(screens[0]).toContain('불러오는 중...');
    expect(screens[5]).toContain('a &lt;1&gt;.jpg');
  });

  it.each([
    ['생산 그림이 있음', [{ id: 9, category: 'production', file_type: 'image', view_url: '/v/9' }]], ['시공 사진만 있음', [{ id: 9, category: 'construction', file_type: 'image' }]],
    ['사진이 없음', []], ['목록이 없는 답', undefined],
  ])('%s', async (_name, attachments) => {
    await expectSame({ html: screen(), answers: { [LIST]: json({ success: true, attachments }) } }, ({ press }) => press(OPEN));
  });

  it.each([['로그인 화면', page(200)], ['끊김', cut], ['거절', json({ success: false }, 403)]])('%s', async (_name, answer) => {
    await expectSame({ html: screen(), answers: { [LIST]: answer } }, ({ press }) => press(OPEN));
  });

  it.each([['주문을 모름', board(button + PHOTOS)], ['창이 없음', board(table(row({ timeline: button })))]])('%s이면 열지 않는다', async (_name, html) => {
    const { log } = await expectSame({ html }, ({ press }) => press(OPEN));
    expect(log).toHaveLength(1);
  });
});

describe('크게 보기', () => {
  it.each([['as', 1], ['as', 5], ['as', -1], ['production', 0], ['drawing', 0]])('%s 갈래의 %s번째', async (category, index) => {
    const tools: Options['tools'] = (note) => ({ GlobalImageViewer: { open: (...values: unknown[]) => note('크게', values) } });
    const { log } = await expectSame(with_({}, { tools }), async ({ press, settle }) => {
      await press(OPEN);
      call('openAttachmentFromCategoryAs', category, index);
      await settle();
    });
    expect(log).toHaveLength(category === 'production' || index === 5 || index === -1 ? 3 : 4);
  });

  it('보여 주는 창이 없으면 알린다', async () => {
    const { log } = await expectSame(with_(), async ({ press }) => {
      await press(OPEN);
      call('openAttachmentFromCategoryAs', 'as', 0);
    });
    expect(log[3]).toContain('알림');
  });
});

describe('사진 지우기', () => {
  const DELETE = 'DELETE /api/orders/7/attachments/1';
  const remove = (...values: unknown[]) => async ({ press, settle }: { press(selector: string): Promise<void>; settle(): Promise<void> }): Promise<void> => {
    await press(OPEN);
    call('deleteAttachmentFromCategoryAs', ...values);
    await settle();
  };

  it.each([['as', 0, '1'], ['as', 0, '']])('지우고 다시 받는다', async (...values) => {
    const { log } = await expectSame(with_({ [DELETE]: json({ success: true }) }), remove(...values));
    expect(log).toHaveLength(7);
  });

  it.each([['번호 없는 사진', 'as', 1, ''], ['없는 사진', 'as', 9, ''], ['없는 자리와 번호', 'as', 9, '1'], ['지울 수 없는 사진', 'drawing', 0, '2']])('%s', async (_name, ...values) => {
    const { log } = await expectSame(with_(), remove(...values));
    expect(log[3]).toContain('알림');
  });

  it('지우지 않겠다고 하면 그대로 둔다', async () => {
    const { log } = await expectSame(with_({}, { confirms: [false] }), remove('as', 0, '1'));
    expect(log).toHaveLength(4);
  });

  it.each(refusals)('%s이면 알린다', async (_name, answer) => {
    const { log } = await expectSame(with_({ [DELETE]: answer }), remove('as', 0, '1'));
    expect(log).toHaveLength(6);
  });
});

describe('AS방에 보내기', () => {
  const push = (result: unknown): Options['tools'] => (note) => ({
    fomsConfirmAndSendAsPush: async (request: unknown) => {
      note('보내기', request);
      if (result instanceof Error) throw result;
      return result;
    },
  });

  it.each([
    ['보냄', { success: true, files_count: 2 }], ['사진 없이 보냄', { success: true }], ['그만둠', { cancelled: true }], ['답이 없음', undefined], ['오류 까닭', { error: '거절' }],
    ['글 까닭', { message: '권한이 없습니다.' }], ['까닭 없음', {}], ['끊김', new Error('끊김')],
  ])('%s', async (_name, result) => {
    await expectSame(with_({}, { tools: push(result) }), async ({ press }) => {
      await press(OPEN);
      await press('#as-modal-channel-push-btn');
    });
  });

  it('보내는 창이 없으면 알리고, 주문을 모르면 아무 일도 하지 않는다', async () => {
    // 화면 스크립트가 보내는 창을 스스로 내놓으므로, 이름 자리를 함수가 아닌 값으로 채워 창이 없는 화면을 만든다.
    const { log } = await expectSame(with_({}, { tools: () => ({ fomsConfirmAndSendAsPush: false }) }), async ({ press }) => {
      await press('#as-modal-channel-push-btn');
      await press(OPEN);
      await press('#as-modal-channel-push-btn');
    });
    expect(log).toHaveLength(4);
  });
});

describe('사진 올리기', () => {
  interface Request { files: File[]; onPrepareProgress(at: object): void; onUploadProgress(at: object): void; onFileDone(done: object): void }
  const names = ['a.png', 'b.png'];
  /** 두 장을 올린다. `results` 는 장마다의 결과다. */
  const uploads = (results: object[], ms = 0): Options['tools'] => (note) => ({
    fomsEnsureAsUploadAnchor: async (orderId: string) => { note('자리', orderId); return { asLogId: 'L9', nextSort: 4 }; },
    fomsAsKindValue: (root: Element) => { note('갈래', root.id); return 'drawing'; },
    fomsUploadOrderAttachmentsBatch: async ({ files, onPrepareProgress, onUploadProgress, onFileDone, ...rest }: Request) => {
      note('올리기', [files.map((file) => file.name), rest]);
      const watch = (): void => { note('진행', document.querySelector('#as-modal-upload-status')?.textContent); };
      onPrepareProgress({ done: 1, total: 2 });
      watch();
      onUploadProgress({ done: 1.4, total: 2 });
      watch();
      if (ms) await new Promise((resolve) => { setTimeout(resolve, ms); });
      files.forEach((originalFile, at) => onFileDone({ entry: { originalFile }, result: results[at] }));
      note('카드', document.querySelector('#erp-attachments-category-gallery')?.outerHTML.replace(/\s*\n\s*/g, ''));
      return { ok: results.filter((one) => (one as { success?: boolean }).success).length, total: files.length };
    },
  });
  const pictures = names.map((name) => picture(name));
  const before = (): void => { vi.spyOn(URL, 'createObjectURL').mockImplementation((file) => `blob:${(file as File).name}`); };
  const add = async ({ press, send, pass }: { press(selector: string): Promise<void>; send(selector: string, event: Event): Promise<boolean>; pass(ms: number): Promise<void> }): Promise<void> => {
    await press(OPEN);
    await press('#as-modal-upload-btn');
    await send(INPUT, choose(INPUT, ...pictures));
    await pass(2600);
  };

  it.each([
    ['모두 올림', [{ success: true }, { success: true }]], ['한 장만 올림', [{ success: true }, { success: false, message: '너무 큽니다.' }]], ['모두 실패', [{ success: false }, {}]],
  ])('%s', async (_name, results) => {
    const { log } = await expectSame(with_({}, { tools: uploads(results), before }), add);
    expect(JSON.stringify(log)).toContain('"sortOrders":[4,5]');
  });

  it("'없습니다' 안내는 치우고 카드를 넣는다", async () => {
    const { log } = await expectSame({ html: screen(), answers: { [LIST]: json({ attachments: [] }) }, tools: uploads([{ success: true }]), before }, add);
    expect(JSON.stringify(log)).not.toContain('등록된 첨부 파일이 없습니다.');
  });

  it('미리보기를 못 만들면 글로 보여 준다', async () => {
    await expectSame(with_({}, {
      tools: uploads([{ success: true }]), before: () => { vi.spyOn(URL, 'createObjectURL').mockImplementation(() => { throw new Error('못 만듦'); }); },
    }), add);
  });

  it.each([
    ['자리를 마련하는 도구가 없음', undefined], ['자리를 못 마련함', () => ({ fomsEnsureAsUploadAnchor: async () => { throw new Error('권한이 없습니다.'); } })],
    ['까닭 없이 못 마련함', () => ({ fomsEnsureAsUploadAnchor: async () => { throw new Error(''); } })],
  ])('%s', async (_name, tools) => {
    await expectSame(with_({}, { before, ...(tools ? { tools } : {}) }), add);
  });

  it('고른 것이 없거나 주문을 모르면 올리지 않는다', async () => {
    const { log } = await expectSame(with_({}, { tools: uploads([]), before }), async ({ press, send }) => {
      await press('#as-modal-upload-btn');
      await send(INPUT, choose(INPUT, ...pictures));
      await press(OPEN);
      await send(INPUT, choose(INPUT));
    });
    expect(log).toHaveLength(3);
  });

  it('올리는 동안 화면을 갈아 끼워도 똑같이 끝난다', async () => {
    await expectSame(with_({}, { tools: uploads([{ success: true }, { success: true }], 500), before }), async (stage) => {
      await stage.press(OPEN);
      await stage.send(INPUT, choose(INPUT, ...pictures));
      stage.keep();
      await stage.swap(screen());
      await stage.pass(500);
      stage.keep();
      await stage.press(OPEN);
      await stage.pass(2600);
    });
  });
});
