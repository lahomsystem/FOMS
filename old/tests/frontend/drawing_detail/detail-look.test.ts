/** 작업실 상세에서 보고 고르는 일이 옛 화면과 같은지 본다. */
import { describe, expect, it, vi } from 'vitest';
import { need } from '../support/screen';
import { json } from '../support/server';
import { calm, hung } from './document';
import { sameDetail, TWO, typed } from './detail-screen';

const ONE = TWO.slice(0, 1);
const target = (at: number): string => `#dw-transfer-target-cards > div:nth-child(${at}) .drawing-target-card`;
const revision = (at: number): string => `#dw-revision-target-cards > div:nth-child(${at}) .drawing-target-card`;

describe('도면 카드', () => {
  it('바꿀 도면을 하나씩, 한꺼번에 고른다', async () => {
    const chosen = await sameDetail(async (screen) => {
      await screen.open();
      await screen.mode('REPLACE');
      await screen.press(target(1));
      await screen.press('#dw-transfer-target-wrap > button');
      const all = document.querySelectorAll('#dw-transfer-target-cards .selected').length;
      await screen.press('#dw-transfer-target-wrap > button');
      await screen.press(`${target(2)} .fw-bold`);
      await screen.press(target(2));
      await screen.press(target(2));
      await screen.mode('APPEND');
      return all;
    });
    expect(chosen).toBe(2);
  });

  it('한 장뿐이면 미리 고르고, 기존 유지면 파일 칸을 감춘다', async () => {
    const seen = await sameDetail(async (screen) => {
      await screen.open({ drawings: ONE });
      await screen.mode('REPLACE');
      const chosen = document.querySelectorAll('#dw-transfer-target-cards input:checked').length;
      await screen.mode('REPLACE');
      await screen.mode('KEEP');
      const hidden = document.querySelectorAll('#dwTransferModal [data-dw-keep-hide][hidden]').length;
      await screen.mode('REPLACE_ALL');
      return { chosen, isHidden: hidden > 0 };
    });
    expect(seen).toEqual({ chosen: 1, isHidden: true });
  });

  it('전달 대기 도면은 창을 열 때마다 모두 골라진다', async () => {
    const words = await sameDetail(async (screen) => {
      await screen.open({ pending: ['s1', 's2'] });
      const button = '#dw-pending-select-toggle';
      await screen.press(button);
      const off = need(document, button).textContent;
      await screen.fire('#dwTransferModal', 'show.bs.modal');
      need<HTMLInputElement>(document, '.dw-pending-checkbox').checked = false;
      await screen.press(button);
      return [off, need(document, button).textContent];
    });
    expect(words).toEqual(['전체 선택', '전체 해제']);
  });
});

describe('수정 요청 창의 큰 그림', () => {
  it('고르는 대로 바뀌고, 누르면 크게 열린다', async () => {
    const opened = await sameDetail(async (screen) => {
      hung.erpReplaceThumbnailsWithPresigned = (root: Element) => { screen.log.push(['작은 그림으로 바꾼다', root.id]); };
      await screen.open({ drawings: [{}, ...TWO, { key: 'k/d3.jpg', filename: '주방.jpg' }] });
      await screen.press(revision(4));
      await screen.press('#dw-revision-drawing-preview-stage img');
      await screen.press('#dw-revision-drawing-preview-stage');
      await screen.press(revision(3));
      await screen.press('#dwRevisionModal .modal-body .mb-3 > button');
      await screen.press('#dwRevisionModal .modal-body .mb-3 > button');
      return screen.count('크게 본다');
    });
    expect(opened).toBe(1);
  });

  it('도면이 없으면 안내 글이 그대로 있다', async () => {
    await sameDetail((screen) => screen.open({ drawings: [] }));
  });
});

describe('고른 파일', () => {
  it('목록으로 보이고 하나씩 뺀다', async () => {
    const left = await sameDetail(async (screen) => {
      await screen.open();
      await screen.choose('transfer', '새 <b>"도면"\'.png', '설명.pdf', '표.xls');
      await screen.press('#dw-transfer-preview [data-file-index="1"] i');
      await screen.press('#dw-transfer-preview [data-file-index="0"]');
      const names = Array.from(need<HTMLInputElement>(document, '#dw-transfer-files').files ?? [], ({ name }) => name);
      await screen.press('#dw-transfer-preview [data-file-index="0"]');
      await screen.choose('revision', '참고.jpg');
      return names;
    });
    expect(left).toEqual(['표.xls']);
  });

  it('참고 파일이 스무 개를 넘으면 알린다', async () => {
    const toast = await sameDetail(async (screen) => {
      await screen.open();
      await screen.choose('revision', ...Array.from({ length: 20 }, (_, index) => `${index}.png`));
      const before = screen.toast();
      await screen.choose('revision', ...Array.from({ length: 21 }, (_, index) => `${index}.png`));
      return [before, screen.toast()];
    });
    expect(toast).toEqual(['', '참고 파일은 20개까지 올릴 수 있습니다. 지금 21개를 골랐습니다.']);
  });

  it('제품을 묻는 스크립트가 그리면 목록을 그리지 않는다', async () => {
    const shown = await sameDetail(async (screen) => {
      let draws = true;
      hung.FomsItemLink = { render: (...args: unknown[]) => { screen.log.push(['제품 줄을 그린다', ...args]); return draws; } };
      await screen.open();
      await screen.choose('transfer', '새.png');
      const count = document.querySelectorAll('#dw-transfer-preview [data-file-index]').length;
      draws = false;
      await screen.choose('transfer', '새.png');
      await screen.choose('revision', '참고.png');
      return count;
    });
    expect(shown).toBe(0);
  });

  it('다른 스크립트가 이름으로 불러 뺀다', async () => {
    await sameDetail(async (screen) => {
      await screen.open();
      await screen.choose('transfer', '가.png', '나.png');
      const remove = hung.removeFileFromPreview as (button: Element, ...ids: string[]) => void;
      remove(need(document, '[data-file-index="1"]'), 'dw-transfer-preview', 'dw-transfer-files');
      screen.look('이름으로 뺐다');
      remove(need(document, '[data-file-index="0"]'), 'dw-transfer-preview', '');
      screen.look('줄만 뺐다');
      vi.stubGlobal('DataTransfer', undefined);
      remove(Object.assign(document.createElement('button')), 'dw-transfer-preview', 'dw-transfer-files');
      const button = document.createElement('button');
      button.dataset.fileIndex = '0';
      remove(button, 'dw-transfer-preview', 'dw-transfer-files');
    });
  });
});

describe('끌어 놓기와 붙여넣기', () => {
  const pasted = (...files: (File | null)[]) => ({
    clipboardData: { items: [{ kind: 'string', getAsFile: () => null }, ...files.map((each) => ({ kind: 'file', type: 'image/webp', getAsFile: () => each }))] },
  });

  it.each(['transfer', 'revision'] as const)('%s 칸에 파일을 더한다', async (kind) => {
    const names = await sameDetail(async (screen) => {
      await screen.open();
      const zone = `#dw-${kind}-dropzone`;
      await screen.fire(zone, 'dragover');
      await screen.fire(zone, 'dragleave');
      await screen.fire(zone, 'drop', { dataTransfer: { files: [] } });
      await screen.fire(zone, 'drop', { dataTransfer: { files: [typed('끌어온.png')] } });
      await screen.fire(zone, 'paste', pasted());
      await screen.fire(zone, 'paste', pasted(null, typed('', 'image/png'), typed('이름.jpg'), typed('', 'image/jpeg'), typed('', 'image/gif'), typed('', 'application/pdf'), typed('', '')));
      await screen.later(800);
      await screen.fire(zone, 'focus');
      await screen.fire(zone, 'blur');
      await screen.press(`${zone} .text-muted`);
      await screen.later(250);
      return Array.from(need<HTMLInputElement>(document, `#dw-${kind}-files`).files ?? [], ({ name, type }) => [name, type]);
    });
    expect(names.map(([name]) => name)).toEqual([
      '끌어온.png', 'clipboard-20260102030405.png', '이름.jpg', 'clipboard-20260102030405-3.jpg', 'clipboard-20260102030405-4.gif',
      'clipboard-20260102030405-5.pdf', 'clipboard-20260102030405-6.png',
    ]);
  });

  it('파일을 넣지 못하는 브라우저에서는 알린다', async () => {
    await sameDetail(async (screen) => {
      await screen.open();
      vi.stubGlobal('DataTransfer', undefined);
      await screen.fire('#dw-transfer-dropzone', 'drop', { dataTransfer: { files: [typed('가.png')] } });
      await screen.fire('#dw-transfer-dropzone', 'paste', pasted(typed('나.png')));
      vi.stubGlobal('DataTransfer', class { constructor() { throw new Error('막혔다'); } });
      await screen.fire('#dw-transfer-dropzone', 'drop', { dataTransfer: { files: [typed('가.png')] } });
    });
  });
});

describe('보는 자리', () => {
  it('제품을 고르고 큰 그림을 연다', async () => {
    const opened = await sameDetail(async (screen) => {
      await screen.open({ pending: ['s1', 's2'] });
      await screen.press('#second-item');
      await screen.press('#rail-gap');
      await screen.press('.dw-pending-thumb:nth-child(2) img');
      const open = hung.openDrawingGatewayImageViewer as (group: string, index?: number) => void;
      open('없는 묶음', 0);
      open('dw_pending');
      delete hung.GlobalImageViewer;
      open('dw_pending', 1);
      return screen.count('크게 본다');
    });
    expect(opened).toBe(2);
  });

  it.each([['?event_id= a:b ', 'event-a-b'], ['?event_id=c', 'request-c'], ['?event_id=zz', 'old-mark'], ['', 'old-mark']])('주소 %s 가 짚은 카드로 옮긴다', async (search, id) => {
    const scrolled = await sameDetail(async (screen) => {
      vi.spyOn(window.location, 'search', 'get').mockReturnValue(search);
      await screen.open();
      await screen.later(180);
      const now = hung.scrolled as unknown[];
      await screen.later(2600);
      return now[0];
    });
    expect(scrolled).toBe(id);
  });

  it('공장 요청 카드가 표시한 카드보다 먼저다', async () => {
    const scrolled = await sameDetail(async (screen) => {
      await screen.open();
      need(document, '#request-c').setAttribute('data-dfr-focus', '');
      await screen.later(180);
      return (hung.scrolled as unknown[])[0];
    });
    expect(scrolled).toBe('request-c');
  });

  it('값을 누르면 복사한다', async () => {
    const copied: string[] = [];
    await sameDetail(async (screen) => {
      vi.stubGlobal('isSecureContext', true);
      vi.spyOn(navigator.clipboard, 'writeText').mockImplementation(async (text) => {
        if (text === '메모 글') throw new Error('막혔다');
        copied.push(text);
        screen.log.push(['복사한다', text]);
      });
      await screen.open();
      for (const id of ['#width', '#empty', '#memo', '#plain']) await screen.press(id);
      await screen.later(2600);
    });
    expect(copied).toEqual(['2400', '손잡이', '2400', '손잡이']);
  });

  it.each([true, false])('클립보드가 없으면 손으로 복사한다(되는지 %s)', async (works) => {
    await sameDetail(async (screen) => {
      vi.stubGlobal('isSecureContext', false);
      (document as unknown as Record<string, unknown>).execCommand = (what: string) => {
        screen.log.push([what, document.querySelector<HTMLTextAreaElement>('body > textarea')?.value]);
        return works;
      };
      await screen.open();
      await screen.press('#width');
    });
  });

  it('기록을 파일로 내려받는다', async () => {
    const text = await sameDetail(async (screen) => {
      const blobs: Blob[] = [];
      await screen.open();
      vi.spyOn(URL, 'createObjectURL').mockImplementation((blob) => { blobs.push(blob as Blob); return 'blob:기록'; });
      await screen.press('#btn-download-history-json');
      return [blobs[0]?.type, await blobs[0]?.text(), (hung.scrolled as string[])[1]];
    });
    expect(text[1]).toContain('첫 전달');
    expect(text[2]).toBe('drawing-history-order-77.json');
  });

  it('창의 단추를 맡은 스크립트가 없으면 새로고침하라고 알린다', async () => {
    const count = await sameDetail(async (screen) => {
      await screen.open();
      for (const id of ['#send-go', '#ok-go', '#edit-go', '#send-close']) await screen.press(id);
      const toasts = document.querySelectorAll('body > .alert').length;
      for (const name of ['CUSTOMER_OK', 'CUSTOMER_SEND', 'REVISION_EDIT']) hung[`__FOMS_DRAWING_${name}_BOUND`] = true;
      for (const id of ['#send-go', '#ok-go', '#edit-go']) await screen.press(id);
      return toasts;
    });
    expect(count).toBe(3);
  });
});

describe('도면 담당자', () => {
  const TEAM = [{ id: 1, name: '홍길동<b>', team: 'DRAWING' }, { id: 2, name: '김철수' }, { id: '이상한 값' }];
  const row = (at: number): string => `#detail-draftsman-list label:nth-child(${at}) input`;

  function bootstrap(log: unknown[], isOpen = true): void {
    const modal = { show: () => log.push(['창을 연다']), hide: () => log.push(['창을 닫는다']) };
    hung.bootstrap = { Modal: { getOrCreateInstance: () => modal, getInstance: (element: unknown) => (element && isOpen ? modal : null) } };
  }

  it('고르고 저장한 뒤 새로 읽는다. 다시 열 때 또 받지 않는다', async () => {
    const sent = await sameDetail(async (screen) => {
      bootstrap(screen.log);
      screen.replies.push(json({ success: true, users: TEAM }), json({ success: true, message: '바꿨습니다' }));
      await screen.open();
      await screen.press('#assign-icon');
      await screen.press('#open-assign');
      need<HTMLInputElement>(document, row(1)).checked = true;
      await screen.press('#btn-save-detail-assign');
      await screen.later(799);
      const early = screen.count('새로 읽는다');
      await screen.later(1);
      return [early, screen.count('새로 읽는다'), screen.sent().length];
    });
    expect(sent).toEqual([0, 1, 2]);
  });

  it('못 받거나 비었거나 거절당하면 알린다', async () => {
    const toast = await sameDetail(async (screen) => {
      bootstrap(screen.log, false);
      await screen.open();
      await screen.press('#open-assign');
      await screen.press('#btn-save-detail-assign');
      screen.replies.push(json({ success: false }), json({ success: true, users: [] }), json({ success: true, users: TEAM }));
      for (let times = 0; times < 3; times += 1) {
        await screen.press('#open-assign');
        await screen.open();
      }
      screen.replies.push(json({ success: true, users: TEAM }));
      await screen.press('#open-assign');
      await screen.later(2600);
      for (const reply of [json({ success: false }), json({ success: false, message: '안 됩니다' }), json({ success: true })]) {
        screen.replies.push(reply);
        await screen.press('#btn-save-detail-assign');
      }
      await screen.press('#btn-save-detail-assign');
      await screen.later(900);
      return screen.count('새로 읽는다');
    });
    expect(toast).toBe(0);
  });
});

describe('화면 갈아 끼우기', () => {
  it('대기 도면은 처음 연 주문의 번호로 지우고, 복사는 화면을 연 만큼 한다', async () => {
    const { sent, copies } = await sameDetail(async (screen) => {
      vi.stubGlobal('isSecureContext', true);
      vi.spyOn(navigator.clipboard, 'writeText').mockImplementation(async (text) => { screen.log.push(['복사한다', text]); });
      await screen.open({ order: 77, pending: ['s1'] });
      await screen.open({ order: 88, pending: ['가/나'] });
      screen.agrees = false;
      await screen.press('.dw-pending-del');
      screen.agrees = true;
      screen.replies.push(json({ success: true }), json({ success: true }, 500), json({ success: false, message: '이미 보냈습니다' }), json(null));
      for (let times = 0; times < 5; times += 1) await screen.press('.dw-pending-del');
      need(document, '.dw-pending-del').removeAttribute('data-sheet-id');
      await screen.press('.dw-pending-del');
      await screen.press('#dw-revision-drawing-preview-stage img');
      await screen.press('#width');
      return { sent: screen.sent()[0]?.[0], copies: screen.count('복사한다') };
    });
    expect(sent).toBe('/api/orders/77/drawing-wizard/pending/%EA%B0%80%2F%EB%82%98');
    expect(copies).toBe(2);
  });

  it('화면이 없는 곳에서는 시작하지 않고, 같은 화면에서 두 번 돌지 않는다', async () => {
    document.body.innerHTML = '';
    vi.resetModules();
    await import('../../../frontend/drawing_detail/screen/detail-main');
    await calm();
    expect(document.body.innerHTML).toBe('');
  });
});
