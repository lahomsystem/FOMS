/** 크게 보기와 붙여넣기가 옛 스크립트와 똑같이 도는지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import type { Attachment } from '../../../frontend/order_edit/shared/attachments';
import { nextTurn } from '../support/turn';
import { asked, reset } from './old-shared';
import { type Desk, el, picture, press, same, server, tell, uploads } from './e3-7-both';

afterEach(() => {
  vi.useRealTimers();
  reset();
});

describe('크게 보기', () => {
  const page = `<div id="erp-attachments-status"></div><div id="erp-attachments-gallery"></div><div id="erp-items"></div><button id="opener"></button>
    <div id="erpAttachmentPreviewModal"><div id="erp-attachment-preview-body"></div><a id="erp-attachment-preview-download"></a><button id="inside"></button>
    <select id="erp-attachment-preview-item-select"></select><button id="erp-attachment-preview-unlink"></button><button id="erp-attachment-preview-delete"></button></div>`;
  const FILES: Attachment[] = [
    { id: 1, category: 'production', filename: '생산.png', file_type: 'image', view_url: '/v1', download_url: '/d1' },
    { id: 2, category: 'measurement', filename: '거실 <1>.png', file_type: 'IMAGE', storage_key: 'orders/7/거실 1.png' },
    { id: 3, category: 'measurement', filename: '현장.mp4', file_type: 'video', view_url: 'https://a.r2.cloudflarestorage.com/x', download_url: '/api/files/download/orders/7/b c.mp4' },
    { id: 4, category: 'drawing', filename: '도면.pdf', file_type: 'file', view_url: '/v4?X-Amz-Signature=1', download_url: '/d4?Signature=2', storage_key: 'k4' },
    { id: 5, category: 'drawing', filename: '', file_type: 'file' },
    { id: 6, category: 'drawing', filename: null, file_type: 'image', view_url: '/v6' },
    { id: 7, category: 'drawing', filename: '옛 도면.png', file_type: 'image', view_url: '/v7', storage_key: 'k7', is_superseded: true },
    { id: 8, category: '모름', filename: '모름.png', file_type: null, view_url: '/v8' },
    { id: 9, category: 'as', filename: 'AS.png', file_type: 'image', view_url: '/v9' },
    { id: 10, category: 'construction', filename: '시공.png', file_type: 'image', view_url: '/v10' },
  ];
  const open = (id: number | string, more?: (desk: Desk) => unknown) => async (desk: Desk) => {
    server({ success: true, attachments: FILES });
    await desk.api.erpLoadAttachments();
    desk.api.erpOpenAttachmentPreview(id);
    desk.shot();
    return more?.(desk);
  };
  it('종류마다 알맞은 화면을 넣고 끊기지 않는 주소를 쓴다', async () => {
    let text = '';
    let shown = '';
    for (const { id } of FILES) {
      text += (await same(page, open(String(id), () => { shown += el('#erpAttachmentPreviewModal').outerHTML; }))).text;
    }
    for (const part of ['/api/files/view/orders/7/%EA%B1%B0%EC%8B%A4%201.png', '/api/files/download/k4', '<video src=\\"/api/files/view/orders/7/b%20c.mp4', '미리보기를 지원하지 않습니다', '거실 &lt;1&gt;.png']) {
      expect(text).toContain(part);
    }
    expect(shown).not.toMatch(/cloudflarestorage|Signature=/);
  });
  it('없는 첨부이거나 창이 없으면 열지 않는다', async () => {
    expect((await same(page, open(99))).text).not.toContain('창 띄움');
    for (const id of ['erpAttachmentPreviewModal', 'erp-attachment-preview-body', 'erp-attachment-preview-download']) {
      expect((await same(page.replace(`id="${id}"`, ''), open(2))).text).not.toContain('창 띄움');
    }
  });
  it('전체 화면에서 넘겨 볼 사진을 목록 차례대로 준다', async () => {
    const photos = (id: number, later?: Attachment[]) => async (desk: Desk) => {
      const given: { fullscreen?: () => unknown } = {};
      Reflect.set(window, 'fomsBindAttachmentPreviewImageZoom', (_body: Element, options: typeof given) => { Object.assign(given, options); });
      await open(id)(desk);
      if (later) {
        server({ success: true, attachments: later });
        await desk.api.erpLoadAttachments();
      }
      return given.fullscreen?.();
    };
    const { result } = await same(page, photos(6));
    expect(result).toMatchObject({ index: 1, files: [{ filename: '거실 <1>.png' }, { filename: '이미지' }, { view_url: '/v10' }, { view_url: '/v9' }, { download_url: '/d1' }] });
    expect((await same(page, photos(7))).result).toMatchObject({ index: 0, files: [{ key: 'k7' }] });
    expect((await same(page, photos(8))).result).toBeNull();
    expect((await same(page, photos(6, FILES.slice(0, 2)))).result).toBeNull();
    expect((await same(page, photos(3))).result).toBeUndefined();
  });
  it('사진을 확대하는 쪽에도 창을 되돌리는 일을 넘긴다', async () => {
    const { text } = await same(page, async (desk) => {
      Reflect.set(window, 'fomsBindAttachmentPreviewModalZoomReset', (_modal: Element, body: string) => { asked.push(['되돌리기 걸기', body]); });
      Reflect.set(window, 'fomsBindAttachmentPreviewImageZoom', (_body: Element, given: { ensureModalReset: () => void }) => { given.ensureModalReset(); });
      await open(2)(desk);
    });
    expect(text.split('"shots"')[1]?.match(/되돌리기 걸기/g)).toHaveLength(4);
  });
  it('창을 닫을 때 커서를 빼고 원래 자리로 돌려준다', async () => {
    const close = (spoil: () => void) => ({ api, shot }: Desk) => {
      api.erpEnsureAttachmentPreviewModalZoomReset();
      api.erpEnsureAttachmentPreviewModalZoomReset();
      el('#opener').focus();
      tell('#erpAttachmentPreviewModal', 'show.bs.modal');
      el('#inside').focus();
      tell('#erpAttachmentPreviewModal', 'hide.bs.modal');
      shot();
      spoil();
      tell('#erpAttachmentPreviewModal', 'hidden.bs.modal');
    };
    const { shots } = await same(page, close(() => {}));
    expect(shots).toMatchObject([{ focused: '' }, { focused: 'opener' }]);
    expect((await same(page, close(() => { el('#opener').remove(); }))).shots.slice(-1)[0]).toMatchObject({ focused: '' });
    await same('', ({ api }) => api.erpEnsureAttachmentPreviewModalZoomReset());
    await same(page, ({ api }) => {
      Reflect.deleteProperty(window, 'fomsBindAttachmentPreviewModalZoomReset');
      api.erpEnsureAttachmentPreviewModalZoomReset();
    });
  });
  it('화면을 갈아 끼운 뒤에도 새 창이 똑같이 돈다', async () => {
    const { shots } = await same(page, async (desk) => {
      await open(2)(desk);
      const api = await desk.go(page);
      await open(6)({ ...desk, api });
      el('#inside').focus();
      tell('#erpAttachmentPreviewModal', 'hide.bs.modal');
    });
    expect(shots.slice(-1)[0]).toMatchObject({ focused: '' });
  });
});

describe('붙여넣기', () => {
  const zone = (id: string, kind: string) => `<div id="${id}" tabindex="0" data-erp-attachment-paste-zone="${kind}"><span id="${id}-in"></span><button id="${id}-button"></button></div>`;
  const page = `<div id="erp-order"><select id="erp-attachments-category"><option value="measurement">실측</option></select>
    <div id="erp-attachments-status"></div><div id="erp-attachments-gallery"></div>${zone('common', 'common')}${zone('lost', 'item')}<div id="outside"></div>
    <div id="erp-items"><div class="erp-item-row"></div><div class="erp-item-row">${zone('item', 'item')}<div class="erp-item-attachments-gallery"></div></div></div>${zone('as-out', 'as-receive')}</div>
    <div id="asReceiveModal" class="show"><p id="blank"></p><textarea id="memo"></textarea><input id="words"><input type="file" id="as-receive-files">
    ${zone('as', 'as-receive')}<div id="as-receive-preview"></div></div>`;
  const item = (file: File | null, { type = file?.type ?? 'image/png', kind = 'file' } = {}) => ({ kind, type, getAsFile: () => file });
  const paste = (selector: string, items: unknown[] | null) => {
    const event = new Event('paste', { bubbles: true, cancelable: true });
    Object.defineProperty(event, 'clipboardData', { value: items && { items } });
    el(selector).dispatchEvent(event);
    asked.push(['막음', event.defaultPrevented]);
  };
  const ready = ({ api }: Desk) => {
    server({ success: true, attachments: [] });
    uploads([[{ success: true }]]);
    api.erpBindAttachmentPasteUpload();
  };
  const PICTURE = [item(picture('image.png'))];
  it('붙인 그림에 시각으로 이름을 지어 올린다', async () => {
    const many = [item(picture('a', 'image/jpeg')), item(picture('b', 'image/webp')), item(picture('c', 'image/gif')), item(picture('d', 'image/bmp')),
      item(picture('e', ''), { type: 'IMAGE/JPEG'.toLowerCase() }), item(null), item(picture('f'), { kind: 'string' }), item(picture('g', 'text/plain'))];
    const { text } = await same(page, async (desk) => { ready(desk); paste('#common-in', many); });
    expect(text).toContain('["capture-20260305-092007.jpg","capture-20260305-092007-2.webp","capture-20260305-092007-3.gif","capture-20260305-092007-4.png","capture-20260305-092007-5.jpg"]');
    expect(text).toContain('붙여넣은 이미지 업로드 완료');
  });
  it('자리마다 갈 곳이 다르다', async () => {
    const at = (selector: string, items: unknown[] | null = PICTURE, focus?: string) => same(page, async (desk) => {
      ready(desk);
      if (focus) el(focus).focus();
      paste(selector, items);
      await nextTurn();
      desk.shot();
    });
    expect((await at('#item-in')).text).toContain('"itemIndex":1');
    expect((await at('#lost-in')).text).toContain('붙여넣을 제품 항목을 찾지 못했습니다.');
    expect((await at('#as-out-in')).text).not.toContain('"올림"');
    expect((await at('#outside')).text).toContain('["막음",false]');
    expect((await at('#outside', PICTURE, '#common')).text).toContain('"올림"');
    for (const none of [null, [], [item(picture('글', 'text/plain'))]]) expect((await at('#common-in', none)).text).toContain('["막음",false]');
  });
  it('누르거나 커서가 들어온 자리를 파랗게 두른다', async () => {
    const { shots } = await same(page, (desk) => {
      ready(desk);
      for (const selector of ['#common-in', '#item-button', '#outside', '#item-in']) { press(selector); desk.shot(); }
      for (const kind of ['focusin', 'focusout']) for (const selector of ['#common', '#outside']) { tell(selector, kind); desk.shot(); }
    });
    expect(shots.slice(0, 4)).toMatchObject([{ focused: 'common' }, { focused: 'common' }, { focused: 'common' }, { focused: 'item' }]);
    expect(JSON.stringify(shots)).toContain('border-primary');
  });
  it('AS 접수 창은 커서를 붙이는 자리로 옮기고 거기서 받는다', async () => {
    const { shots, text } = await same(page, async (desk) => {
      ready(desk);
      const back = async (work: () => void) => { el('#words').focus(); work(); desk.shot(); await vi.advanceTimersByTimeAsync(250); desk.shot(); };
      await back(() => tell('#asReceiveModal', 'shown.bs.modal'));
      await back(() => press('#blank'));
      await back(() => press('#memo'));
      await back(() => press('#as-receive-files'));
      tell('#as-receive-files', 'mousedown');
      for (const focus of ['#as', '#memo', '#words', '#as-receive-files']) {
        el(focus).focus();
        paste('#blank', PICTURE);
        desk.shot();
        await vi.advanceTimersByTimeAsync(800);
        desk.shot();
      }
      paste('#blank', []);
      el('#as').blur();
      el('#asReceiveModal').classList.remove('show');
      press('#blank');
    });
    expect(shots.slice(0, 8).map((one) => (one as { focused: string }).focused)).toEqual(['as', 'as', 'as', 'as', 'words', 'words', 'words', 'as']);
    expect(text).toContain('["막음",true]');
    expect(text).toContain('capture-20260305-0920');
  });
  it('다시 붙여도 한 번만 받고, 화면을 갈아 끼우면 새 창에서 받는다', async () => {
    const { text } = await same(page, async (desk) => {
      ready(desk);
      desk.api.erpBindAttachmentPasteUpload();
      paste('#common-in', PICTURE);
      paste('#blank', PICTURE);
      await nextTurn();
      const api = await desk.go(page);
      ready({ ...desk, api });
      paste('#item-in', PICTURE);
      paste('#blank', PICTURE);
    });
    expect(text.match(/\["올림",\["capture/g)?.length).toBeGreaterThan(1);
    await same(page, (desk) => {
      const heard = () => { asked.push(['문서까지 올라옴']); };
      document.addEventListener('paste', heard);
      ready(desk);
      el('#erp-order').outerHTML = '<div id="erp-order"></div>';
      desk.api.erpBindAttachmentPasteUpload();
      paste('#blank', PICTURE);
      paste('#blank', []);
      document.removeEventListener('paste', heard);
    });
    await same('<div id="asReceiveModal"></div>', ready);
    await same('<div id="erp-order"></div><div id="asReceiveModal"></div>', ready);
    await same('<div id="erp-order"></div>', ready);
  });
});
