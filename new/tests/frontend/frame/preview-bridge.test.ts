import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import newWindow from '../../../templates/frame/pieces/preview_window.html?raw';
import { plainHtml } from '../support/screen';
import { VIEWER, clearPictures, sameAsOld, type Piece, type Player, type Script } from './pictures_player';

const PHOTO = { id: 3, view_url: '/a.jpg', download_url: '/a-down.jpg', filename: 'a.jpg', file_type: 'IMAGE', storage_key: 'orders/a' };
const VIDEO = { view_url: '/b', file_type: 'video', key: 'orders/b' };
const PDF = { view_url: '/c.pdf', filename: 'c.jpg', file_type: 'file' };
const NAMED = { filename: 'D.HEIC' };
const LIST = [PDF, PHOTO, null, VIDEO, NAMED];

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => {
  clearPictures();
  vi.useRealTimers();
});

const same = (script: Script, before?: Script, pieces: Piece[] = ['zoom', 'open', 'bridge']): Promise<Player> => (
  sameAsOld({ pieces, html: plainHtml(newWindow) + VIEWER, before }, script));

const openings: [string, unknown[]][] = [
  ['없음', [null]], ['목록 없음', [PHOTO]], ['빈 기록', [{}]], ['한 장뿐인 목록', [PHOTO, [PHOTO], 0]],
  ['목록 속 사진', [PHOTO, LIST, 1]], ['목록 속 영상', [VIDEO, LIST]], ['이름으로 알아본 사진', [NAMED, LIST, 4]],
  ['볼 수 없는 파일', [PDF, LIST, 0]], ['번호로 찾음', [{ ...PHOTO, view_url: '/new.jpg' }, LIST, 3]],
  ['주소로 찾음', [{ ...PHOTO }, LIST, 0]], ['번호 자리가 빔', [{ ...VIDEO }, LIST, 2]], ['끝내 못 찾음', [{ ...PHOTO, view_url: '/new.jpg' }, LIST]],
  ['볼 것이 하나뿐인 목록', [PHOTO, [PDF, PHOTO], 1]], ['목록이 아님', [PHOTO, 'list', 0]],
];

test.each(openings.flatMap(([name, given]) => [true, false].map((phone) => [name, phone, given] as const)))('기록으로 연다: %s · 휴대폰 %s', async (_name, phone, given) => {
  await same((player) => player.run('fomsOpenAttachmentPreviewFromRecord', ...given), (player) => player.bigViewer({ phone }));
});

test('휴대폰에서는 목록째 열어 옆으로 넘긴다', async () => {
  const player = await same((one) => one.run('fomsOpenAttachmentPreviewFromRecord', VIDEO, LIST), (one) => one.bigViewer({ phone: true }));
  expect(player.log).toContainEqual(['크게 보기', [
    { view_url: '/a.jpg', download_url: '/a-down.jpg', filename: 'a.jpg', key: 'orders/a' },
    { view_url: '/b', download_url: '/b', filename: '이미지', key: 'orders/b' },
    { view_url: '', download_url: '', filename: 'D.HEIC', key: '' },
  ], 1]);
});

const direct = [1, '/x.mp4', '/x-down.mp4', 'x.mp4', 'video'];

test.each([[true, '크게 보기'], [false, '알림']])('미리 보기 창을 못 열면 크게 보기 창으로, 그것도 없으면 알린다 (있음 %s)', async (viewer, expected) => {
  const player = await same((one) => {
    one.run('openAttachmentPreviewModal', ...direct);
  }, (one) => { if (viewer) one.bigViewer(); }, ['bridge']);
  expect(player.log.map((entry) => (entry as unknown[])[0])).toContain(expected);
});

test('주소가 비어 미리 보기 창이 거절해도 크게 보기 창으로 넘긴다', async () => {
  await same((player) => {
    player.run('openAttachmentPreviewModal', 1, '', '', '', 'image');
    player.run('openAttachmentPreviewModal', ...direct);
  }, (player) => player.bigViewer());
});
