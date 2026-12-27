/** 수정 요청 · 취소 · 도면방 보내기. 옛 화면과 새 화면이 같은 것을 묻고 보내는지 본다. */
import { describe, expect, it } from 'vitest';
import { need } from '../support/screen';
import { delayed, json, page } from '../support/server';
import { BUNDLE } from './card-screen';
import { hung } from './document';
import { type DetailScreen, type Page, sameDetail, TWO, typed, uploaded } from './detail-screen';

const GO = '#btn-submit-revision';
const ONE = TWO.slice(0, 1);

const opened = <T>(scene: (screen: DetailScreen) => Promise<T>, given: Page = {}): Promise<T> => sameDetail(async (screen) => {
  await screen.open(given);
  return scene(screen);
});

const urls = (screen: DetailScreen): string[] => screen.sent().map(([url]) => String(url));

function lastBody(screen: DetailScreen): Record<string, unknown> {
  return JSON.parse(String((screen.sent().pop()?.[1] as RequestInit).body)) as Record<string, unknown>;
}

describe('수정 요청', () => {
  it('메모와 대상 도면을 살피고 묻는다', async () => {
    const { count, body, went } = await opened(async (screen) => {
      await screen.press(GO);
      screen.write('revision', '  손잡이 바꿔 주세요 ');
      await screen.press(GO);
      await screen.press('#dw-revision-target-cards > div:nth-child(2) .drawing-target-card');
      screen.agrees = false;
      await screen.press(GO);
      const count = screen.sent().length;
      screen.agrees = true;
      hung.fomsDrawingRevisionExtras = () => ({ urgent: true });
      screen.replies.push(json({ success: true, message: '보냈습니다' }));
      await screen.press(GO);
      return { count, body: lastBody(screen), went: screen.went() };
    });
    expect(count).toBe(0);
    expect(body).toEqual({ note: '손잡이 바꿔 주세요', files: [], target_drawing_keys: ['k/d2.pdf'], urgent: true });
    expect(went).toHaveLength(1);
  });

  it('참고 파일은 스무 개까지 보낸다', async () => {
    const sent = await opened(async (screen) => {
      const files = Array.from({ length: 21 }, (_, index) => typed(`${index}.png`));
      screen.write('revision', '메모');
      screen.setFiles('revision', files);
      await screen.press(GO);
      const before = screen.count('묻는다');
      screen.setFiles('revision', files.slice(1));
      screen.agrees = false;
      await screen.press(GO);
      return [before, screen.count('묻는다')];
    }, { drawings: ONE });
    expect(sent).toEqual([0, 1]);
  });

  it('거절 · 끊김 · 두 번 누름', async () => {
    const count = await opened(async (screen) => {
      screen.write('revision', '메모');
      screen.replies.push(json({ success: false, message: '지금은 안 됩니다' }), json({ success: false }), json({ success: false, message: BUNDLE }), page(500));
      for (let times = 0; times < 5; times += 1) await screen.press(GO);
      const [first, second] = [delayed(), delayed()];
      screen.replies.push(first.reply, second.reply);
      await screen.press(GO);
      await screen.press(GO);
      await screen.open({ order: 88 });
      first.send(json({ success: true }));
      second.send(json({ success: false, message: '이미 요청했습니다' }));
      await screen.later(2600);
      return screen.sent().length;
    }, { drawings: ONE });
    expect(count).toBe(7);
  });

  it('참고 파일을 서버를 거쳐 올리고, 올리지 못한 것은 뺀다', async () => {
    const files = await opened(async (screen) => {
      screen.write('revision', '메모');
      await screen.choose('revision', '가.png', '나.png', '다.png', '라.png');
      screen.uploads.push(uploaded({ success: true, file: { key: 'k/가' } }), uploaded({ success: false, message: '너무 큽니다' }), 'error', uploaded({ success: true }));
      screen.replies.push(json({ success: true }));
      await screen.press(GO);
      return lastBody(screen).files;
    }, { drawings: ONE });
    expect(files).toEqual([{ key: 'k/가' }]);
  });

  it('진행 막대 스크립트가 없으면 그냥 올린다', async () => {
    const files = await opened(async (screen) => {
      screen.write('revision', '메모');
      await screen.choose('revision', '가.png');
      for (const name of ['uploadWithProgress', 'fomsPrepareUploadFiles', 'fomsGetUploadQueuePolicy']) delete hung[name];
      screen.replies.push(json({ success: true, file: '올라간 것' }), json({ success: true }));
      await screen.press(GO);
      return lastBody(screen).files;
    }, { drawings: ONE });
    expect(files).toEqual(['올라간 것']);
  });

  it('저장소에 바로 올린다. 빠진 자리는 하나씩 다시 얻는다', async () => {
    const { files, sent } = await opened(async (screen) => {
      screen.write('revision', '메모');
      await screen.choose('revision', '가.png', '나.png');
      screen.replies.push(
        json({ success: true, sessions: [{ client_id: '파일-0', upload_url: 'https://store.test/가', key: 'k/가' }] }),
        json({}), json({ upload_url: 'https://store.test/나', key: 'k/나' }),
        json({ success: true, file: '가' }), json({}), json({ success: true, file: '나' }), json({ success: true }),
      );
      await screen.press(GO);
      return { files: lastBody(screen).files, sent: urls(screen) };
    }, { drawings: ONE, direct: true });
    expect(files).toEqual(['가', '나']);
    expect(sent).toHaveLength(7);
  });

  it.each<[string, ReturnType<typeof json>[]]>([
    ['자리를 하나도 못 얻으면', []],
    ['자리의 답이 이상하면', [json({ success: true, sessions: '없음' }), json(null)]],
    ['거절당하면', [json({ success: false, sessions: [{ client_id: '파일-0', upload_url: 'https://store.test/가' }] }), json({ success: false })]],
    ['저장소가 거절하면', [json({ success: true, sessions: [{ client_id: '파일-0', upload_url: 'https://store.test/가' }] }), json({}, 403)]],
  ])('%s 서버를 거쳐 올린다', async (_name, replies) => {
    const count = await opened(async (screen) => {
      screen.write('revision', '메모');
      await screen.choose('revision', '가.png');
      screen.replies.push(...replies);
      screen.uploads.push(uploaded({ success: true, file: '가' }));
      await screen.press(GO);
      return screen.count('올린다');
    }, { drawings: ONE, direct: true });
    expect(count).toBe(1);
  });

  it('바로 올린 뒤 적지 못하면 그 파일만 뺀다', async () => {
    const files = await opened(async (screen) => {
      screen.write('revision', '메모');
      await screen.choose('revision', '가.png');
      screen.replies.push(json({ success: true, sessions: [{ client_id: '파일-0', upload_url: 'https://store.test/가' }] }), json({}), json({ success: false }), json({ success: true }));
      await screen.press(GO);
      return lastBody(screen).files;
    }, { drawings: ONE, direct: true });
    expect(files).toEqual([]);
  });

  it('다른 스크립트가 이름으로 불러 올린다', async () => {
    const results = await opened(async (screen) => {
      const upload = hung.fomsDrawingUploadRevisionFiles as (files: File[]) => Promise<unknown[]>;
      screen.uploads.push(uploaded({ success: true, file: '가' }));
      return [await upload([typed('가.png')]), await upload([])];
    });
    expect(results).toEqual([['가'], []]);
  });
});

/** 누르면 묻고 보내는 단추들. */
const SAVES: [selector: string, url: string, asks: number][] = [
  ['#btn-cancel-transfer', '/api/orders/77/cancel-transfer', 1],
  ['#btn-cancel-revision', '/api/orders/77/cancel-revision-request', 1],
  ['#btn-cancel-revision-mobile', '/api/orders/77/cancel-revision-request', 1],
  ['#check-1', '/api/orders/77/request-revision-check', 0],
  ['#check-2', '/api/orders/77/request-revision-check', 0],
];

describe('취소와 반영 표시', () => {
  it.each(SAVES)('%s', async (button, url, asks) => {
    const { sent, went, count } = await opened(async (screen) => {
      screen.agrees = false;
      if (asks) await screen.press(button);
      const count = screen.sent().length;
      screen.agrees = true;
      screen.replies.push(json({ success: false, message: '안 됩니다' }), json({ success: false }), json({ success: false, message: BUNDLE }), page(500));
      for (let times = 0; times < 5; times += 1) await screen.press(button);
      screen.replies.push(json({ success: true }), json({ success: true, message: '했습니다' }));
      const went = screen.went().length;
      await screen.press(button);
      await screen.press(button);
      return { sent: urls(screen), went: [went, screen.went().length], count };
    });
    expect(count).toBe(0);
    expect(new Set(sent)).toEqual(new Set([url]));
    expect(went).toEqual([0, 2]);
  });

  it('고객에게 보낸 도면이면 경고 창을 먼저 연다', async () => {
    const said = await opened(async (screen) => {
      screen.agrees = false;
      const button = need(document, '#btn-cancel-transfer');
      let opens = true;
      hung.fomsDrawingCancelWarn = (...args: Element[]) => { screen.log.push(['경고 창을 연다', ...args.map(({ id }) => id)]); return opens; };
      button.setAttribute('data-customer-sent-text-mobile', '고객에게 보냈어요(휴대폰)');
      await screen.press('#btn-cancel-transfer');
      hung.__FOMS_DRAWING_URGENT_PC_BOUND = true;
      await screen.press('#btn-cancel-transfer');
      opens = false;
      button.setAttribute('data-customer-sent-text-pc', '고객에게 보냈어요');
      await screen.press('#btn-cancel-transfer');
      delete hung.fomsDrawingCancelWarn;
      await screen.press('#btn-cancel-transfer');
      return screen.said();
    });
    expect(said).toEqual(['고객에게 보냈어요(휴대폰)', '고객에게 보냈어요', '고객에게 보냈어요']);
  });
});

describe('도면방 보내기', () => {
  const PUSH = '#dw-btn-drawing-room-push';
  const ASKS_MANAGER = json({ success: false, error: 'manager_room_unresolved', message: '담당자 방이 없습니다.' });
  const ASKS_NOTE = json({ success: false, message: '재전송 시 변경 내용을 적어 주세요.' });

  it('보내고 어디로 갔는지 알린다', async () => {
    const { count, isOff } = await opened(async (screen) => {
      screen.agrees = false;
      await screen.press(PUSH);
      const count = screen.sent().length;
      screen.agrees = true;
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.press(PUSH);
      await screen.press(PUSH);
      const isOff = need<HTMLButtonElement>(document, PUSH).disabled;
      late.send(json({ success: true, files_count: 2, manager_room_sent: true }));
      await screen.later(2600);
      screen.replies.push(json({ success: true, files_count: 2 }), json({ success: true, message: '일부만 갔습니다' }), json({ success: true, manager_room_sent: true }),
        json({ success: true }), json({ success: false, message: '막혔습니다' }), json({ success: false, error: 'no_room' }), json({ success: false, message: BUNDLE }), json({ success: false }), page(500));
      for (let times = 0; times < 10; times += 1) await screen.press(`${PUSH}${times % 2 ? '-mobile' : ''}`);
      return { count, isOff };
    });
    expect(count).toBe(0);
    expect(isOff).toBe(true);
  });

  it('담당자 방이 없거나 다시 보내는 것이면 묻는다', async () => {
    const body = await opened(async (screen) => {
      screen.answers = [null, '   ', ' 손잡이 변경 '];
      screen.replies.push(ASKS_NOTE, ASKS_NOTE, ASKS_MANAGER, ASKS_NOTE, json({ success: true, files_count: 2 }));
      for (let times = 0; times < 3; times += 1) await screen.press(PUSH);
      const body = lastBody(screen);
      screen.answers = ['두 번째'];
      screen.replies.push(ASKS_NOTE, json({ success: true }), json({ success: false, error: 'manager_room_unresolved' }), json({ success: true }));
      await screen.press(PUSH);
      await screen.press(PUSH);
      const { confirm } = window;
      window.confirm = (text) => confirm(text) && !text?.includes('담당자를 먼저');
      screen.replies.push(ASKS_MANAGER);
      await screen.press(PUSH);
      return body;
    });
    expect(body).toEqual({ order_id: 77, push_kind: 'drawing_room', change_note: '손잡이 변경', allow_without_manager_room: true });
  });

  it('도면이 없으면 묻지 않는다', async () => {
    const said = await opened(async (screen) => {
      await screen.press(PUSH);
      return screen.said();
    }, { drawings: [] });
    expect(said).toEqual([]);
  });
});
