import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { page } from './parts_player';
import { VIEWER, clearPictures, sameAsOld, type Player, type Script, type Spot } from './pictures_player';

const WINDOW = `<button id="opener">열기</button>
  <div id="modal" class="modal show" tabindex="-1"><div id="body"><img src="/a.jpg"><p>현관 사진</p></div></div>${VIEWER}`;
const STAGE = '.erp-attachment-preview-zoom-stage';
const PHOTO = '#body img';
const FILES = [null, { filename: '주소 없음' }, { view_url: '/a.jpg' }, { key: 'orders/1/b.jpg', filename: 'b' }];

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => {
  clearPictures();
  vi.useRealTimers();
});

const same = (script: Script, before?: Script): Promise<Player> => sameAsOld({ pieces: ['zoom'], html: WINDOW, before }, script);
const look = (): string => document.querySelector<HTMLElement>(PHOTO)!.style.transform;
const bind = (player: Player, options?: unknown): void => player.run('fomsBindAttachmentPreviewImageZoom', player.part('#body'), options);

/** 전체 화면으로 이어지게 묶은 사진. */
function bindFullscreen(player: Player, more: object = {}): void {
  bind(player, { fullscreen: () => ({ files: FILES, index: 3, ...more }) });
}

function drag(player: Player, to: Spot, more: object = {}): void {
  player.pointer(STAGE, 'down', [100, 100], 1, more);
  player.pointer(STAGE, 'move', to, 1, more);
  player.pointer(STAGE, 'up', to, 1, more);
}

test('한 번 누르면 잠시 뒤 두 배, 다시 누르면 원래 크기', async () => {
  await same((player) => {
    bind(player);
    player.click(PHOTO);
    player.pass(249);
    player.pass(1);
    expect(look()).toContain('scale(2)');
    player.click(PHOTO);
    player.click(PHOTO);
    player.pass(250);
    player.click(PHOTO);
    player.click(PHOTO);
    player.fire(PHOTO, 'dblclick');
    player.pass(500);
    ['Enter', ' ', 'a'].forEach((key) => player.key(key, player.part(PHOTO)));
  });
});

test('휠과 두 손가락으로 키우고 줄인다', async () => {
  await same((player) => {
    bind(player, null);
    for (let turn = 0; turn < 60; turn += 1) player.wheel(STAGE, turn < 30 ? -1 : 1);
    player.touch(STAGE, 'move', [[0, 0], [0, 50]]);
    player.touch(STAGE, 'start', [[0, 0], [0, 50]]);
    player.touch(STAGE, 'start', [[0, 0]]);
    player.touch(STAGE, 'move', [[0, 0]]);
    player.touch(STAGE, 'move', [[0, 0], [0, 180]]);
    player.touch(STAGE, 'move', [[0, 0], [0, 150]]);
    player.touch(STAGE, 'end', [[0, 0]]);
    player.touch(STAGE, 'move', [[0, 0], [0, 10]]);
    player.wheel(STAGE, 1);
  });
  expect(look()).toContain('scale(1.88)');
});

test('확대한 사진만 끌리고, 끈 뒤에 오는 누름은 건너뛴다', async () => {
  await same((player) => {
    bind(player);
    drag(player, [150, 150]);
    player.key('Enter', player.part(PHOTO));
    drag(player, [104, 96]);
    drag(player, [105, 100]);
    player.click(PHOTO);
    player.pass(300);
    drag(player, [900, 900]);
    drag(player, [-900, -900]);
    drag(player, [150, 150], { pointerType: 'mouse', button: 2 });
    drag(player, [150, 150], { pointerType: 'mouse' });
    player.stage = { width: 0, height: 0 };
    drag(player, [900, 900]);
    player.click(PHOTO);
    player.click(PHOTO);
    player.pass(300);
    expect(look()).toBe('translate(0px, 0px) scale(1)');
  });
});

test('손가락이 하나 더 닿으면 끌기를 그만둔다', async () => {
  await same((player) => {
    bind(player);
    player.key('Enter', player.part(PHOTO));
    player.pointer(STAGE, 'down', [100, 100], 1);
    player.pointer(STAGE, 'move', [130, 130], 2);
    player.pointer(STAGE, 'up', [130, 130], 9);
    player.pointer(STAGE, 'move', [130, 130], 1);
    player.pointer(STAGE, 'down', [100, 100], 2);
    player.pointer(STAGE, 'down', [100, 100], 3);
    player.pointer(STAGE, 'move', [160, 160], 1);
    player.pointer(STAGE, 'cancel', [100, 100], 2);
    player.pointer(STAGE, 'cancel', [100, 100], 3);
    drag(player, [140, 140]);
    // 밖에서 뗀 손가락은 세어 둔 채로 남아 다음 끌기가 먹지 않는다.
    player.pointer(STAGE, 'down', [100, 100], 4);
    player.held.clear();
    player.pointer(STAGE, 'down', [100, 100], 5);
    player.pointer(STAGE, 'move', [180, 180], 5);
  });
});

test('다시 묶어도 듣기는 한 벌이고 새 목록을 쓴다', async () => {
  await same((player) => {
    const ready = vi.fn();
    bind(player, { ensureModalReset: ready, fullscreen: { files: [{ url: '/old.jpg' }] } });
    bind(player, { fullscreen: { files: [{ url: '/new.jpg' }] } });
    player.click(PHOTO);
    bind(player);
    player.click(PHOTO);
    player.pass(300);
    player.run('fomsResetAttachmentPreviewZoom', player.part(PHOTO));
    player.run('fomsResetAttachmentPreviewZoom', null);
    player.run('fomsApplyAttachmentPreviewZoom', player.part(PHOTO), player.part(STAGE));
    player.run('fomsBindAttachmentPreviewImageZoom', null);
    player.run('fomsBindAttachmentPreviewImageZoom', player.part('#opener'));
    player.log.push(ready.mock.calls.length);
  }, (player) => player.bigViewer());
});

const closings: [string, Script][] = [
  ['글쇠', (player) => { player.key('a', player.part('#modal')); player.key('Escape', player.part('#modal')); }],
  ['창의 단추', () => { (page.GlobalImageViewer as { close(): void }).close(); }],
  ['미리 보기 창이 먼저 닫힘', (player) => { player.part('#modal').classList.remove('show'); player.key('Escape'); }],
  ['미리 보기 창이 사라짐', (player) => { player.part('#modal').remove(); player.key('Escape'); }],
];

test.each(closings)('전체 화면으로 열고 닫는다: %s', async (_name, close) => {
  const player = await same((one) => {
    bindFullscreen(one);
    one.click(PHOTO);
    one.fire(PHOTO, 'dblclick');
    one.fire('#viewer-button', 'focusin');
    one.fire(PHOTO, 'focusin');
    close(one);
    one.note('닫은 뒤');
  }, (one) => one.bigViewer());
  player.key('Escape');
  expect(player.log.pop()).toEqual(expect.arrayContaining(['keydown · 막음 false · 밖에서 들음 1']));
});

test('닫은 뒤 포커스를 둘 곳을 정할 수 있다', async () => {
  const player = await same((one) => {
    bindFullscreen(one, { index: -1, returnFocus: one.part('#opener'), modalEl: one.part('#modal') });
    one.key(' ', one.part(PHOTO));
    one.click(PHOTO);
    one.key('Escape');
    one.key('Escape');
  }, (one) => one.bigViewer());
  expect(player.log).toContainEqual(['크게 보기', [{ view_url: '/a.jpg' }, { key: 'orders/1/b.jpg', filename: 'b' }], 0]);
  expect(document.activeElement?.id).toBe('opener');
});

const failing: [string, Script, unknown][] = [
  ['크게 보기 창이 없음', () => {}, { files: FILES }],
  ['열다가 오류', (player) => player.bigViewer({ broken: true }), { files: FILES }],
  ['창 자리가 없음', (player) => { player.bigViewer(); player.part('#global-image-viewer').remove(); }, { files: FILES }],
  ['열어도 안 보임', () => { page.GlobalImageViewer = { open: () => {} }; }, { files: FILES }],
  ['열 파일이 없음', (player) => player.bigViewer(), { files: [null, {}] }],
  ['빈 목록', (player) => player.bigViewer(), { files: [] }],
  ['목록을 못 얻음', (player) => player.bigViewer(), () => { throw new Error('목록 없음'); }],
  ['목록이 없다고 함', (player) => player.bigViewer(), () => null],
];

test.each(failing)('전체 화면을 못 열면 제자리에서 키운다: %s', async (_name, before, fullscreen) => {
  await same((player) => {
    bind(player, { fullscreen });
    player.click(PHOTO);
    player.pass(300);
    expect(look()).toContain('scale(2)');
    player.fire(PHOTO, 'dblclick');
    player.run('fomsOpenAttachmentPreviewFullscreen', typeof fullscreen === 'function' ? null : fullscreen);
    player.key('Escape');
  }, before);
});

test('미리 보기 창을 여닫을 때 정한 일을 차례로 한다', async () => {
  const player = await same((one) => {
    const did = (what: string) => (): void => { one.log.push(what); };
    const hooks = {
      saveFocusOnShow: true, onShow: did('열림'), releaseFocusOnHide: did('포커스 놓음'), onHide: did('닫는 중'),
      restoreFocusOnHidden: did('포커스 돌려줌'), onHidden: did('닫힘'),
    };
    const modal = one.part('#modal') as HTMLElement & { _fomsPreviewReturnFocus?: Element };
    one.run('fomsBindAttachmentPreviewModalZoomReset', null, 'body', hooks);
    one.run('fomsBindAttachmentPreviewModalZoomReset', modal, 'body', hooks);
    one.run('fomsBindAttachmentPreviewModalZoomReset', modal, 'body', hooks);
    bind(one);
    one.key('Enter', one.part(PHOTO));
    one.fire(modal, 'show.bs.modal');
    one.log.push(modal._fomsPreviewReturnFocus?.id);
    one.part('#opener').focus();
    ['show', 'hide', 'hidden'].forEach((step) => one.fire(modal, `${step}.bs.modal`));
    one.log.push(modal._fomsPreviewReturnFocus?.id);
    one.part('#body').innerHTML = '';
    one.fire(modal, 'hidden.bs.modal');
  });
  const did = player.log.filter((entry) => ['열림', '포커스 놓음', '닫는 중', '포커스 돌려줌', '닫힘'].includes(entry as string));
  expect(did.slice(0, 6)).toEqual(['열림', '열림', '포커스 놓음', '닫는 중', '포커스 돌려줌', '닫힘']);
});
