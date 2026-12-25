import { describe, expect, it } from 'vitest';
import { cut, delayed, json, page } from '../support/server';
import type { Reply } from '../support/server';
import { answered, only, same, urls } from './pc-list-screen';
import type { Did, Screen } from './pc-list-screen';

const FILES = '/api/orders/7/attachments';
const BUTTON = '.erp-btn-attachments-preview[data-order-id="7"]';
const GALLERY = '#erp-attachments-category-gallery';
const file = (id: number, category: string, more: object = {}): object => ({
  id, category, filename: `사진${id}.jpg`, file_type: 'image', mid_url: `/m/${id}`, view_url: `/v/${id}`, download_url: `/d/${id}`, can_delete: true, ...more,
});
const answer = (...attachments: object[]) => json({ success: true, attachments });
const always = (reply: ReturnType<Reply>): Reply => () => reply;
const open = (...files: object[]) => ({ replies: { [`GET ${FILES}`]: always(answer(...files)) } });
/** 옛 카드는 onclick, 새 카드는 data-* 로 누름을 적어 자리로 찾는다. */
const eye = (index: number): string => `${GALLERY} > div:nth-child(${index + 1}) [title="미리보기"]`;
const bin = (index: number): string => `${GALLERY} > div:nth-child(${index + 1}) [title="삭제"]`;
const tab = (index: number): string => `#erp-attachments-category-tabs > button:nth-child(${index + 1})`;
const alerts = (did: Did[]): unknown[] => only(did, 'alert').map(([text]) => text);

describe('첨부 창 열기', () => {
  it('분류별로 나눠 보이고, 탭을 누르면 그 분류의 카드를 그린다', async () => {
    const files = [
      file(1, 'measurement'), file(2, ' Drawing '), file(3, 'construction', { can_delete: false }), file(4, 'as', { file_type: 'video' }), file(5, '모르는 분류', { mid_url: '', thumbnail_view_url: '/t/5' }),
      file(6, '', { filename: '<b>"홍길동\' & `$1`.jpg', mid_url: null, view_url: null, download_url: null }), file(7, 'as', { file_type: 'video', view_url: '', can_delete: 'true' }), { id: 8 },
    ];
    const did = await same(open(...files), async ({ press, look }) => {
      await press(BUTTON);
      look('처음');
      for (const index of [1, 2, 3, 0]) {
        await press(tab(index));
        look(`탭 ${index}`);
      }
    });
    expect(only(did, '창')).toEqual([['erpAttachmentsCategoryModal']]);
    expect(only(did, 'fetch')).toEqual([[FILES, undefined]]);
  });

  it.each([
    ['실측이 비면 도면', ['construction', 'drawing'], '도면'],
    ['도면도 비면 시공', ['as', 'construction'], '시공'],
    ['셋 다 비면 빈 실측', ['as'], '실측'],
    ['생산만 있으면 빈 실측', ['production'], '실측'],
  ])('%s 탭부터 연다', async (_, categories, label) => {
    const active: string[] = [];
    await same(open(...categories.map((category, id) => file(id + 1, category))), async ({ press, find }) => {
      await press(BUTTON);
      active.push(find('#erp-attachments-category-tabs .btn-primary').textContent?.trim().split(/\s/)[0] ?? '');
    });
    expect(active).toEqual([label, label]);
  });

  it('생산 탭은 파일이 있을 때만 있고 누르면 열린다', async () => {
    const did = await same(open(file(1, 'measurement'), file(2, 'production')), async ({ press, look }) => {
      await press(BUTTON);
      await press(tab(4));
      look('생산');
    });
    expect(String(only(did, '모양')[0]?.[1])).toContain('/m/2');
  });

  it.each([
    ['첨부가 없으면', always(answer()), '첨부 파일이 없습니다.'],
    ['거절이면(400)', always(json({ success: false, message: '거절' }, 400)), '첨부 파일이 없습니다.'],
    ['권한이 없으면(403)', always(json({ success: false }, 403)), '첨부 파일이 없습니다.'],
    ['답이 비었으면', always(json(null)), '첨부 파일이 없습니다.'],
    ['오류 화면이 오면', always(page(500)), '첨부 파일을 불러올 수 없습니다.'],
    ['끊기면', always(cut), '첨부 파일을 불러올 수 없습니다.'],
  ])('%s 알리고 창을 열지 않는다', async (_, reply, text) => {
    const did = await same({ replies: { [`GET ${FILES}`]: reply } }, async ({ press }) => { await press(BUTTON); });
    expect(alerts(did)).toEqual([text]);
    expect(only(did, '창')).toEqual([]);
  });

  it('한 번 읽은 첨부는 다시 묻지 않고, 끊긴 뒤에는 다시 묻는다', async () => {
    let count = 0;
    const did = await same({ replies: { [`GET ${FILES}`]: () => ((count += 1) % 2 ? cut : answer(file(1, 'as'))) } }, async ({ press }) => {
      for (let turn = 0; turn < 3; turn += 1) await press(BUTTON);
    });
    expect(urls(did)).toEqual([FILES, FILES]);
    expect(only(did, '창')).toHaveLength(2);
  });

  it('답이 오기 전에 두 번 누르면 두 번 묻고 두 번 연다', async () => {
    const did = await same(open(file(1, 'as')), async ({ find }) => {
      find(BUTTON).click();
      find(BUTTON).click();
      await answered();
    });
    expect(urls(did)).toEqual([FILES, FILES]);
    expect(only(did, '창')).toHaveLength(2);
  });

  it('화면을 떠났다 돌아오면 첨부를 처음부터 읽는다', async () => {
    const did = await same({ ...open(file(1, 'as')), without: ['badge'] }, async ({ press, comeBack }) => {
      await press(BUTTON);
      await comeBack();
      await press(BUTTON);
    });
    expect(urls(did)).toEqual([FILES, FILES]);
  });
});

describe('크게 보기', () => {
  const files = [file(1, 'as'), file(2, 'as', { file_type: 'video' }), file(3, 'as', { file_type: 'file', filename: '견적.pdf', view_url: '/v/3' })];
  const pressAll = async ({ press }: Screen): Promise<void> => {
    await press(BUTTON);
    await press(tab(3));
    await press(`${GALLERY} img`);
    for (const index of [0, 1, 2]) await press(eye(index));
  };

  it('그림과 눈 단추는 공용 미리보기로 연다', async () => {
    const did = await same(open(...files), pressAll);
    expect(only(did, '미리보기')).toHaveLength(4);
  });

  it('휴대폰에서는 사진과 영상을 묶어 사진 창으로 연다', async () => {
    const before = (): void => { Object.assign(window, { fomsIsMobileImageViewer: () => true }); };
    const did = await same({ ...open(...files), before }, pressAll);
    Reflect.deleteProperty(window, 'fomsIsMobileImageViewer');
    expect(only(did, '사진 창').map(([, index]) => index)).toEqual([0, 0, 1]);
    expect(only(did, '미리보기')).toHaveLength(1);
  });

  it('공용 미리보기가 없으면 사진 창으로 바로 열고, 그것도 없으면 알린다', async () => {
    const did = await same({ ...open(...files), without: ['bigView'] }, pressAll);
    expect(only(did, '사진 창').map(([, index]) => index)).toEqual([0, 0, 1, 2]);
    const none = await same({ ...open(...files), without: ['bigView'], before: () => { Reflect.deleteProperty(window, 'GlobalImageViewer'); } }, pressAll);
    expect(alerts(none)).toEqual(Array.from({ length: 4 }, () => '이미지 뷰어를 불러올 수 없습니다.'));
  });
});

describe('첨부 지우기', () => {
  const ONE = `DELETE ${FILES}/1`;
  const setting = (reply: Reply, ...left: object[]) => {
    let count = 0;
    const before = (): void => { count = 0; };
    return { before, replies: { [`GET ${FILES}`]: () => ((count += 1) === 1 ? answer(file(1, 'as'), file(2, 'as')) : answer(...left)), [ONE]: reply } };
  };
  const remove = async ({ press }: Screen): Promise<void> => {
    await press(BUTTON);
    await press(tab(3));
    await press(bin(0));
  };

  it('묻고 지운 뒤 첨부를 다시 읽어 보던 분류를 그대로 연다', async () => {
    const did = await same(setting(always(json({ success: true })), file(3, 'measurement'), file(2, 'as')), remove);
    expect(only(did, 'confirm')).toEqual([['첨부 파일을 삭제하시겠습니까?']]);
    expect(only(did, 'fetch')).toEqual([[FILES, undefined], [`${FILES}/1`, { method: 'DELETE' }], [FILES, undefined]]);
    expect(String(only(did, '모양')[0]?.[1])).toContain('/m/2');
  });

  it('마지막 파일을 지우면 없다고 알린다', async () => {
    const did = await same(setting(always(json({ success: true }))), remove);
    expect(alerts(did)).toEqual(['첨부 파일이 없습니다.']);
  });

  it('묻는 창에서 그만두면 보내지 않는다', async () => {
    const did = await same({ ...setting(always(json({ success: true }))), agree: false }, remove);
    expect(urls(did)).toEqual([FILES]);
  });

  it.each([
    ['400', always(json({ success: false, message: '이미 지운 파일입니다.' }, 400)), '이미 지운 파일입니다.'],
    ['409', always(json({ success: true }, 409)), '첨부 파일 삭제에 실패했습니다.'],
    ['403', always(json({ success: false }, 403)), '첨부 파일 삭제에 실패했습니다.'],
    ['오류 화면', always(page(500)), '첨부 파일 삭제 중 오류가 발생했습니다.'],
    ['끊김', always(cut), '첨부 파일 삭제 중 오류가 발생했습니다.'],
  ])('지우지 못하면(%s) 까닭을 알리고 화면은 그대로 둔다', async (_, reply, text) => {
    const did = await same(setting(reply), remove);
    expect(alerts(did)).toEqual([text]);
    expect(urls(did)).toEqual([FILES, `${FILES}/1`]);
  });

  it('두 번 누르면 두 번 묻고 두 번 보낸다', async () => {
    const did = await same({ replies: { [`GET ${FILES}`]: always(answer(file(1, 'as'), file(2, 'as'))), [ONE]: always(json({ success: true })) } }, async (screen) => {
      await screen.press(BUTTON);
      await screen.press(tab(3));
      void screen.press(bin(0));
      await screen.press(bin(0));
    });
    expect(urls(did).filter((url) => url === `${FILES}/1`)).toHaveLength(2);
  });

  it('지우는 중에 다른 화면으로 갔다 돌아와도 지운 뒤 첨부를 다시 읽는다', async () => {
    let gate = delayed();
    const did = await same({ without: ['badge'], replies: { [`GET ${FILES}`]: always(answer(file(1, 'as'), file(2, 'as'))), [ONE]: () => gate.reply } }, async (screen) => {
      gate = delayed();
      await remove(screen);
      screen.leave();
      gate.send(json({ success: false, message: '거절' }, 409));
      await answered();
      await screen.comeBack();
      await screen.press(BUTTON);
    });
    expect(alerts(did)).toEqual(['거절']);
    expect(urls(did)).toEqual([FILES, `${FILES}/1`, FILES]);
  });

  it('지우면 펼쳐 둔 상세도 다음에 펼칠 때 다시 읽는다', async () => {
    const detail = json({ success: true, structured_data: {} });
    const left = setting(always(json({ success: true })), file(2, 'as'));
    const did = await same({ before: left.before, replies: { ...left.replies, 'GET /api/orders/7/detail-payload': always(detail) } }, async (screen) => {
      await screen.unfold(7);
      await remove(screen);
      await screen.unfold(7);
    });
    expect(urls(did)).toEqual(['/api/orders/7/detail-payload', FILES, `${FILES}/1`, FILES, FILES]);
  });
});
