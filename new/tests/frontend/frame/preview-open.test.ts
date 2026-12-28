import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import newBundle from '../../../templates/frame/pieces/preview_bundle.html?raw';
import newWindow from '../../../templates/frame/pieces/preview_window.html?raw';
import oldWindow from '../../../templates/partials/shared/foms_attachment_preview_modal.html?raw';
import oldBundle from '../../../templates/partials/shared/foms_mobile_queue_attachment_preview_bundle.html?raw';
import { plainHtml } from '../support/screen';
import { page } from './parts_player';
import { VIEWER, clearPictures, sameAsOld, type Piece, type Player, type Script } from './pictures_player';

const thumb = (id: string, more = ''): string => `<span id="${id}" data-foms-erp-attachment-view-url="/${id}.jpg"
  data-foms-erp-attachment-download-url="/${id}-down.jpg" data-foms-erp-attachment-label="${id} &quot;사진&quot;" ${more}></span>`;
const more = '<b id="more" data-foms-erp-attachment-preview-more>+2</b>';
const gallery = (inside: string, readOnly = true): string => `<div data-foms-erp-attachment-preview-gallery
  data-foms-erp-attachment-preview-readonly="${readOnly}">${inside}</div>`;
const FULL = gallery(thumb('a') + thumb('b') + '<span id="blank" data-foms-erp-attachment-view-url=""></span>'
  + thumb('c', 'class="queue-card__attach-thumb--gallery-only"') + thumb('d', 'class="foms-queue-card-v2__attach-thumb--gallery-only"') + more);
const WINDOW = plainHtml(newWindow) + VIEWER;

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => {
  clearPictures();
  vi.useRealTimers();
});

const same = (script: Script, cards = FULL, before?: Script, pieces: Piece[] = ['zoom', 'open']): Promise<Player> => (
  sameAsOld({ pieces, html: cards + WINDOW, before }, script));

test('창의 모양은 옛 템플릿과 같다', () => {
  expect(plainHtml(newWindow).trim()).toBe(plainHtml(oldWindow).trim());
});

test('묶음은 옛 것과 같은 조건에서 확대 다음에 열기를 싣는다', () => {
  const condition = /\{% (?:if|endif).*?%\}/g;
  expect(newBundle.match(condition)).toEqual(oldBundle.match(condition));
  const names = (text: string): string[] => Array.from(text.matchAll(/data-foms-run-once .*asset_url\('(.*?)'/g), (found) => found[1]!);
  expect(names(oldBundle)).toEqual(['js/foms/attachment-preview-zoom.js', 'js/foms/erp-attachment-preview-open.js']);
  expect(names(newBundle)).toEqual(['dist/frame-preview-zoom.js', 'dist/frame-preview-open.js']);
});

const requests: unknown[] = [
  undefined, null, {}, { viewUrl: '  ' }, { viewUrl: ' /a.jpg ', filename: '<b>"현관"</b> & \'거실\'' },
  { viewUrl: '/a.jpg', downloadUrl: '#', readOnly: false }, { viewUrl: '/a.jpg', downloadUrl: ' ', readOnly: true },
  { viewUrl: '/v.mp4?a=1&b="2"', fileType: 'VIDEO', filename: '영상' }, { viewUrl: '/v.mp4', fileType: 'video', readOnly: false },
  { viewUrl: '/x.pdf', downloadUrl: '/x-down.pdf', fileType: 'file', filename: '견적.pdf' }, { viewUrl: '/x.pdf', fileType: 'file' },
];

test.each([false, true])('파일마다 맞는 모양으로 연다 (휴대폰 %s)', async (phone) => {
  await same((player) => {
    for (const request of requests) {
      player.run('fomsOpenErpAttachmentPreviewModal', request);
      player.run('fomsOpenErpAttachmentPreview', request && { ...request, label: '이름표' });
      player.part('#erpAttachmentPreviewModal').classList.remove('show');
    }
  }, FULL, (player) => player.bigViewer({ phone }));
});

test('연 사진을 누르면 전체 화면으로 이어지고, 창을 닫으면 확대가 풀린다', async () => {
  const player = await same((one) => {
    const photo = '#erp-attachment-preview-body img';
    one.run('fomsOpenErpAttachmentPreviewModal', { viewUrl: '/a.jpg' });
    one.click(photo);
    one.key('Escape');
    delete page.GlobalImageViewer;
    one.key('Enter', one.part(photo));
    one.fire('#erpAttachmentPreviewModal', 'hidden.bs.modal');
  }, FULL, (one) => one.bigViewer());
  expect(player.log).toContainEqual(['크게 보기', [{ view_url: '/a.jpg', download_url: '/a.jpg', filename: '이미지' }], 0]);
});

test('확대 스크립트나 부트스트랩이 없어도 연다', async () => {
  await same((player) => player.run('fomsOpenErpAttachmentPreviewModal', { viewUrl: '/a.jpg' }), FULL, () => { delete page.bootstrap; }, ['open']);
});

test('창이 없는 화면에서는 열지 않았다고 알린다', async () => {
  await same((player) => {
    player.part('#erpAttachmentPreviewModal').remove();
    player.run('fomsOpenErpAttachmentPreviewModal', { viewUrl: '/a.jpg' });
  });
});

const cards: [string, string][] = [
  ['여러 장', FULL], ['고칠 수 있는 묶음', gallery(thumb('a') + thumb('b') + more, false)],
  ['한 장', gallery(thumb('a') + more)], ['숨은 것 없음', gallery(thumb('a') + thumb('b') + more)],
];

test.each(cards.flatMap(([name, html]) => [true, false].map((viewer) => [name, viewer, html] as const)))('사진 카드 %s · 크게 보기 창 %s', async (_name, viewer, html) => {
  await same((player) => {
    document.querySelectorAll<HTMLElement>('[data-foms-erp-attachment-view-url]').forEach((node) => {
      player.click(`#${node.id}`);
      ['Enter', ' ', 'a'].forEach((key) => player.key(key, node));
    });
    player.click('#more');
    ['Enter', ' ', 'a'].forEach((key) => player.key(key, player.part('#more')));
    document.querySelector('#a')?.removeAttribute('data-foms-erp-attachment-view-url');
    player.click('#a');
    player.click('#more');
  }, html, (player) => { if (viewer) player.bigViewer(); });
});

test.each(['htmx:afterSwap', 'foms:main-content-swapped', '이름으로 부름'])('나중에 온 카드도 묶는다: %s', async (how) => {
  await same((player) => {
    document.body.insertAdjacentHTML('beforeend', `<section id="box">${gallery(thumb('late'))}</section>`);
    player.click('#late');
    if (how === '이름으로 부름') {
      player.run('fomsMountErpAttachmentPreviewGalleries', player.part('#box'));
      player.run('fomsMountErpAttachmentPreviewGalleries');
    } else player.fire(how.startsWith('htmx') ? document.body : document, how);
    player.click('#late');
    player.click('#a');
    player.log.push(Object.keys(player.part('#box > div')));
  });
});

test('옛 스크립트가 먼저 돌았으면 아무 일도 하지 않는다', async () => {
  await same((player) => {
    player.click('#a');
    player.log.push(typeof page.fomsOpenErpAttachmentPreview);
  }, FULL, () => { page.__FOMS_ERP_ATTACHMENT_PREVIEW_OPEN_BOUND = '1'; });
  expect(page.fomsOpenErpAttachmentPreview).toBeUndefined();
});

test('문서를 읽는 중이면 다 읽은 뒤에 묶는다', async () => {
  await same((player) => {
    player.click('#a');
    player.fire(document, 'DOMContentLoaded');
    player.click('#a');
  }, FULL, () => { vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading'); });
});
