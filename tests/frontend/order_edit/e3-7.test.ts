/** 첨부 올리기 · 지우기 · 크게 보기 · 붙여넣기가 옛 스크립트와 똑같이 도는지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { nextTurn } from '../support/turn';
import { alerts, asked, reset } from './old-shared';
import { choose, type Desk, el, picture, same, server, uploads } from './e3-7-both';

afterEach(() => {
  vi.useRealTimers();
  reset();
});

const CATEGORIES = ['measurement', 'drawing', 'construction', 'as', 'production'];
const page = (category = 'measurement', phone = false) => `<div class="${phone ? 'erp-order-mobile-form' : ''}" data-erp-order-id="7">
  <select id="erp-attachments-category">${CATEGORIES.map((one) => `<option value="${one}" ${one === category ? 'selected' : ''}>${one}</option>`).join('')}</select>
  <button id="pick" data-erp-common-attachment-gallery-trigger="1"></button><button id="camera"></button>
  <input type="file" id="erp-attachments-input"><input type="file" id="erp-attachments-gallery-input">
  <div id="erp-attachments-status"></div>
  <div id="erp-attachments-progress" class="d-none"><div id="erp-attachments-progress-bar"></div></div>
  <div id="erp-attachments-gallery"><p>먼저 있던 것</p></div><div id="erp-items"></div></div>`;
const LIST = { success: true, attachments: [{ id: 1, category: 'measurement', filename: '새 사진.jpg', file_type: 'image', view_url: '/v1' }] };
const pickCategory = (value: string) => { el<HTMLSelectElement>('#erp-attachments-category').value = value; };
const say = (answer: boolean) => { window.confirm = (text) => { asked.push(['물음', text]); return answer; }; };
const OK = { success: true };
const TWO = () => [picture('거실 <1>.png'), picture('현장.mp4', 'video/mp4')];

describe('파일 고르기', () => {
  const opened = (selector: string | null) => ({ api }: Desk) => {
    for (const id of ['erp-attachments-input', 'erp-attachments-gallery-input']) {
      document.getElementById(id)?.addEventListener('click', () => { asked.push(['고르는 창', id]); });
    }
    return api.erpUploadSelectedAttachments(selector === null ? undefined : document.querySelector(selector));
  };
  it('누른 단추에 맞는 파일 칸을 연다', async () => {
    expect((await same(page(), opened('#pick'))).text).toContain('["고르는 창","erp-attachments-gallery-input"]');
    for (const source of ['#camera', '#erp-attachments-input', null]) {
      expect((await same(page(), opened(source))).text).toContain('["고르는 창","erp-attachments-input"]');
    }
    const noGallery = page().replace('id="erp-attachments-gallery-input"', '');
    expect((await same(noGallery, opened('#pick'))).text).toContain('["고르는 창","erp-attachments-input"]');
  });
  it('파일 칸이 없으면 알리고, 주문서를 못 쓰면 아무 일도 안 한다', async () => {
    expect((await same('<div id="erp-attachments-status"></div>', opened(null))).text).toContain('업로드할 파일을 선택하세요.');
    expect((await same(page(), opened('#pick'), 0)).text).not.toContain('고르는 창');
  });
  it('고른 파일이 있으면 올리고 칸을 비운다', async () => {
    const { text } = await same(page(), async ({ api }) => {
      server(LIST);
      uploads([[OK, OK]]);
      choose('#erp-attachments-gallery-input', TWO());
      let emptied = 0;
      Object.defineProperty(el('#erp-attachments-gallery-input'), 'value', { configurable: true, get: () => '', set: () => { emptied += 1; } });
      await api.erpUploadSelectedAttachments(el('#pick'));
      return emptied;
    });
    expect(text).toContain('"result":1');
    expect(text).toContain('"folder":"orders/7/measurement"');
  });
});

describe('올리기', () => {
  const send = (category: string, prepare: () => void, files = TWO) => async ({ api, shot }: Desk) => {
    pickCategory(category);
    server(LIST);
    uploads([[OK, { success: false }]], { progress: shot });
    prepare();
    await api.erpUploadCommonAttachmentFiles(files());
  };
  it.each([['PC', false], ['폰', true]])('%s 에서 임시 칸과 진행 막대를 보이고 끝나면 목록을 다시 받는다', async (_name, phone) => {
    for (const direct of [true, false]) {
      const { text } = await same(page('measurement', phone), send('measurement', () => { Reflect.set(window, 'USE_DIRECT_UPLOAD', direct); }));
      expect(text).toContain('업로드 중... (2개)');
      expect(text).toContain('이미지 최적화 중... (1/2)');
      expect(text).toContain('50%');
      expect(text).toContain('실패');
      expect(text).toContain('업로드 완료: 1/2');
      expect(text).toContain(`"useDirectUpload":${direct}`);
      expect(text).toContain('/api/orders/7/attachments');
      expect(text).toContain('grayscale(80%)');
    }
  });
  it('올릴 것이 없거나 주문서를 못 쓰거나 번호가 없으면 올리지 않는다', async () => {
    expect((await same(page(), send('drawing', () => {}, () => []))).text).toContain('업로드할 파일을 선택하세요.');
    for (const enabled of [true, false]) {
      const { text } = await same(page(), send('drawing', () => { window.alert = (words) => { alerts.push(words); }; }), enabled ? -1 : 0);
      expect(text).not.toContain('"올림"');
    }
  });
  it('목록 자리와 진행 막대가 없어도 올린다', async () => {
    const { text } = await same('<div id="erp-attachments-status"></div>', async ({ api }) => {
      server(LIST);
      uploads([[OK]]);
      await api.erpUploadCommonAttachmentFiles([picture('가.png')], { statusVerb: '보내기', doneVerb: '보냄' });
    });
    expect(text).toContain('보냄: 1/1');
    expect(text).toContain('"category":"measurement"');
  });
  it('AS 사진은 붙을 기록을 만든 뒤 차례를 이어 올린다', async () => {
    const anchor = (make: () => unknown) => () => {
      Reflect.set(window, 'fomsAsKindValue', (root: Element | null) => `종류 ${root?.id}`);
      Reflect.set(window, 'fomsEnsureAsUploadAnchor', async (id: number) => { asked.push(['기록', id]); return make(); });
    };
    const { text } = await same(page(), send('as', anchor(() => ({ asLogId: 31, nextSort: 4 }))));
    expect(text).toContain('"asLogId":31,"asKind":"종류 erp-attachments-category","sortOrders":[4,5]');
    const noKind = () => { anchor(() => ({ asLogId: 31, nextSort: 0 }))(); Reflect.deleteProperty(window, 'fomsAsKindValue'); };
    expect((await same(page(), send('as', noKind))).text).toContain('"asKind":"","sortOrders":[0,1]');
    expect((await same(page(), send('as', () => {}))).text).toContain('AS 첨부 위치를 준비하지 못했습니다.');
    for (const [thrown, shown] of [[new Error('기록 없음'), '기록 없음'], ['글로 던짐', '글로 던짐'], [null, 'AS 첨부 위치를 만들지 못했습니다.']] as const) {
      const failed = await same(page(), send('as', anchor(() => { throw thrown; })));
      expect(failed.text).toContain(shown);
      expect(failed.text).not.toContain('"올림"');
    }
  });
  it('최종 도면이 있으면 묻고 올린다', async () => {
    const finals = (current: unknown, answer: boolean) => () => {
      Reflect.set(window, '__erpLastStructuredData', { drawing_current_files: current });
      say(answer);
    };
    const current = [{ key: 'a' }, { key: ' ' }, null, { key: 'b' }];
    const sent = await same(page(), send('drawing', finals(current, true)));
    expect(sent.text).toContain('ERP 에 있습니다(2장)');
    expect(sent.text).toContain('"ackDrawingFinal":true');
    const stopped = await same(page(), send('drawing', finals(current, false)));
    expect(stopped.text).toContain('도면 업로드를 취소했습니다.');
    expect(stopped.text).not.toContain('"올림"');
    for (const none of [[], [{ key: '' }], '글', undefined]) {
      expect((await same(page(), send('drawing', finals(none, false)))).text).toContain('"ackDrawingFinal":false');
    }
    expect((await same(page(), send('construction', finals(current, false)))).text).not.toContain('물음');
  });
  it('서버가 되돌린 파일만 물어보고 한 번 더 올린다', async () => {
    const back = (count?: number) => ({ success: false, error: 'DRAWING_FINAL_EXISTS', data: count === undefined ? undefined : { count } });
    const again = (answer: boolean, count?: number, category = 'drawing') => async ({ api }: Desk) => {
      pickCategory(category);
      Reflect.set(window, 'fomsEnsureAsUploadAnchor', async () => ({ asLogId: 3, nextSort: 5 }));
      server(LIST);
      say(answer);
      uploads([[OK, back(count), null, back(9)], [OK, OK]]);
      await api.erpUploadCommonAttachmentFiles(['가', '나', '다', '라'].map((name) => picture(name)));
    };
    const { text } = await same(page(), again(true, 3));
    expect(text).toContain('ERP 에 있습니다(3장)');
    expect(text).toContain('["올림",["나","라"]');
    expect(text).toContain('업로드 완료: 3/4');
    expect((await same(page(), again(true))).text).toContain('ERP 에 있습니다(1장)');
    expect((await same(page(), again(false, 3))).text).toContain('업로드 완료: 1/4');
    expect((await same(page(), again(true, 3, 'as'))).text).toContain('"sortOrders":[6,8],"ackDrawingFinal":true');
  });
  it('이미 확인하고 올렸으면 되돌아와도 다시 묻지 않는다', async () => {
    const { text } = await same(page(), send('drawing', () => {
      Reflect.set(window, '__erpLastStructuredData', { drawing_current_files: [{ key: 'a' }] });
      say(true);
      uploads([[{ success: false, error: 'DRAWING_FINAL_EXISTS' }, OK], [OK]]);
    }));
    expect(text.match(/"물음"/g)?.length).toBe(text.match(/"올림"/g)?.length);
  });
});

describe('지우기', () => {
  const remove = (answer: boolean, ...answers: unknown[]) => async ({ api }: Desk) => {
    say(answer);
    server(...answers);
    await api.erpDeleteAttachment(5);
  };
  it('물어본 뒤 지우고 목록을 다시 받는다', async () => {
    const { text } = await same(page(), remove(true, OK, LIST));
    expect(text).toContain('["/api/orders/7/attachments/5","DELETE"],["/api/orders/7/attachments","GET"]');
    expect(text).toContain('삭제 완료');
    expect((await same(page(), remove(false, OK))).text).not.toContain('DELETE');
  });
  it('못 지우면 까닭을 보여 준다', async () => {
    expect((await same(page(), remove(true, { success: false, message: '권한 없음' }))).text).toContain('권한 없음');
    expect((await same(page(), remove(true, { success: false }))).text).toContain('삭제 실패');
    expect((await same(page(), remove(true, new Error('끊김')))).text).toContain('끊김');
  });
});

describe('올리거나 지우는 사이 화면 옮기기', () => {
  const leave = (orderId: number, work: (desk: Desk, done: Promise<void>) => Promise<unknown>) => async (desk: Desk) => {
    let finish = () => {};
    const done = new Promise<void>((resolve) => { finish = resolve; });
    server(LIST);
    const working = work(desk, done);
    await nextTurn();
    const api = await desk.go(page() + '<div id="erpAttachmentPreviewModal"><div id="erp-attachment-preview-body"></div><a id="erp-attachment-preview-download"></a></div>', orderId);
    desk.shot();
    finish();
    await working;
    api.erpOpenAttachmentPreview(1);
  };
  const upload = ({ api }: Desk, hold: Promise<void>) => {
    uploads([[OK]], { hold });
    return api.erpUploadCommonAttachmentFiles([picture('가.png')]);
  };
  it.each([[7], [8]])('올리는 사이 %i번 주문으로 가면 그 화면이 제 목록을 다시 받고 새 사진이 열린다', async (orderId) => {
    const { text } = await same(page(), leave(orderId, upload));
    expect(text).toContain(`"/api/orders/${orderId}/attachments"`);
    expect(text).toContain('["창 띄움","erpAttachmentPreviewModal"]');
  });
  it('지우는 사이 옮겨도 그 화면의 목록을 다시 받는다', async () => {
    const { text } = await same(page(), leave(8, ({ api }, done) => {
      say(true);
      const answered = window.fetch;
      vi.stubGlobal('fetch', async (url: string, options?: RequestInit) => {
        if (options?.method === 'DELETE') await done;
        return answered(url, options);
      });
      return api.erpDeleteAttachment(5);
    }));
    expect(text).toContain('"/api/orders/8/attachments"');
  });
  it('되돌아온 도면은 다시 올릴 때 떠 있는 주문에 올린다', async () => {
    const { text } = await same(page('drawing'), leave(8, ({ api }, hold) => {
      pickCategory('drawing');
      say(true);
      uploads([[{ success: false, error: 'DRAWING_FINAL_EXISTS' }], [OK]], { hold });
      return api.erpUploadCommonAttachmentFiles([picture('가.png')]);
    }));
    expect(text).toContain('"folder":"orders/7/drawing"');
    expect(text).toContain('"folder":"orders/8/drawing"');
  });
});
