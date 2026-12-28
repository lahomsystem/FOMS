import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { clearPictures, sameAsOld, type Player, type Script, type Spot } from './pictures_player';

const GALLERY = `<div data-foms-lightbox-gallery>
  <img id="a" src="/a-small.jpg" data-foms-lightbox-src="/a.jpg" alt="현관 사진">
  <img id="b" src="/b-small.jpg" data-foms-lightbox-src="" data-foms-lightbox-name="거실">
  <img id="c" data-foms-lightbox-src="/c.jpg" data-foms-lightbox-download="/c-down.jpg">
</div><div data-foms-lightbox-gallery id="empty"></div>`;
const STAGE = '.foms-lightbox__stage';
const PHOTO = '.foms-lightbox__img';

beforeEach(() => { vi.useFakeTimers(); });
afterEach(() => {
  clearPictures();
  vi.useRealTimers();
});

const same = (script: Script, html = GALLERY, before?: Script): Promise<Player> => sameAsOld({ pieces: ['lightbox'], html, before }, script);
const look = (): string => document.querySelector<HTMLElement>(PHOTO)!.style.transform;

function zoomIn(player: Player, times: number): void {
  for (let turn = 0; turn < times; turn += 1) player.wheel(STAGE, -1);
}

function swipe(player: Player, from: Spot, to: Spot): void {
  player.touch(STAGE, 'start', [from]);
  player.touch(STAGE, 'move', [to]);
  player.touch(STAGE, 'end', [], [to]);
}

test('누르면 열리고 단추와 화살표 글쇠로 끝없이 넘긴다', async () => {
  await same((player) => {
    player.click('#b');
    ['next', 'next', 'prev', 'prev'].forEach((way) => player.click(`.foms-lightbox__nav--${way}`));
    ['ArrowLeft', 'ArrowRight', 'Tab', 'Escape', 'ArrowRight'].forEach((key) => player.key(key));
    player.click('#a');
    player.click(PHOTO);
    player.click('.foms-lightbox');
    player.click('#c');
    expect(document.querySelectorAll('.foms-lightbox')).toHaveLength(1);
    player.click('.foms-lightbox__close');
  });
  expect(document.querySelector(PHOTO)?.getAttribute('src')).toBe('/c.jpg');
});

test.each([1, 0.8, 1.5])('화면 배율 %s 에서 휠로 키우고 끌고 돌린다', async (zoom) => {
  await same((player) => {
    document.documentElement.setAttribute('data-foms-ui-zoom', String(zoom));
    player.click('#a');
    zoomIn(player, 12);
    const drag = (to: Spot): void => {
      player.fire(STAGE, 'mousedown', { button: 0, clientX: 100, clientY: 100 });
      player.fire(window, 'mousemove', { clientX: to[0], clientY: to[1] });
      player.fire(window, 'mouseup');
      player.fire(window, 'mousemove', { clientX: 0, clientY: 0 });
    };
    drag([130, 160]);
    drag([2000, -2000]);
    player.click('[data-action="rotate"]');
    drag([-2000, 2000]);
    for (let turn = 0; turn < 40; turn += 1) player.wheel(STAGE, turn < 25 ? -1 : 1);
    drag([90, 80]);
    for (let turn = 0; turn < 30; turn += 1) player.wheel(STAGE, 1);
    drag([90, 80]);
    for (let turn = 0; turn < 3; turn += 1) player.click('[data-action="rotate"]');
    player.click('.foms-lightbox__nav--next');
  });
  expect(look()).toBe('translate(0px,0px) scale(1) rotate(0deg)');
});

test('두 번 누르면 두 배, 다시 누르면 원래 크기', async () => {
  await same((player) => {
    player.click('#a');
    player.fire(STAGE, 'dblclick');
    expect(look()).toContain('scale(2)');
    player.fire(STAGE, 'mousedown', { button: 2, clientX: 1, clientY: 1 });
    player.fire(window, 'mousemove', { clientX: 90, clientY: 90 });
    player.fire(STAGE, 'mousedown', { button: 0, clientX: 1, clientY: 1 });
    player.key('Escape');
    player.fire(window, 'mousemove', { clientX: 90, clientY: 90 });
    player.wheel(STAGE, -1);
    player.click('#a');
    player.fire(STAGE, 'dblclick');
    player.fire(STAGE, 'dblclick');
  });
});

test('두 손가락으로 키우고, 하나를 떼면 이어서 끈다', async () => {
  await same((player) => {
    player.click('#a');
    player.touch(STAGE, 'move', [[0, 0], [0, 100]]);
    player.touch(STAGE, 'end', []);
    player.touch(STAGE, 'start', [[100, 100], [100, 200]]);
    player.touch(STAGE, 'move', [[100, 100], [100, 330]]);
    player.touch(STAGE, 'end', [[100, 100]], [[100, 330]]);
    player.touch(STAGE, 'move', [[140, 260]]);
    player.touch(STAGE, 'start', [[1, 1], [2, 2], [3, 3]]);
    player.touch(STAGE, 'move', [[1, 1], [2, 2], [3, 3]]);
    player.touch(STAGE, 'end', [], [[300, 260]]);
    player.touch(STAGE, 'start', [[100, 100], [100, 400]]);
    player.touch(STAGE, 'move', [[100, 100], [100, 103]]);
    player.touch(STAGE, 'end', [], [[400, 100]]);
  });
  expect(document.querySelector(PHOTO)?.getAttribute('src')).toBe('/a.jpg');
});

test.each([false, true])('옆으로 밀면 넘긴다 (움직임 줄이기 %s)', async (reduced) => {
  await same((player) => {
    player.click('#a');
    swipe(player, [200, 100], [152, 100]);
    swipe(player, [200, 100], [153, 100]);
    swipe(player, [100, 100], [148, 100]);
    swipe(player, [100, 100], [300, 100]);
    zoomIn(player, 1);
    swipe(player, [100, 100], [300, 100]);
  }, GALLERY, () => { vi.spyOn(window, 'matchMedia').mockReturnValue({ matches: reduced } as MediaQueryList); });
  expect(document.querySelector(PHOTO)?.getAttribute('src')).toBe(reduced ? '/a.jpg' : '/c.jpg');
});

test.each([true, false])('크게 보기 창을 쓰는 기기 %s', async (phone) => {
  await same((player) => {
    player.click('#c');
    player.run('fomsOpenLightboxUrl', '/one.jpg', { downloadUrl: '/down.jpg', filename: '도면.jpg' });
    player.run('fomsOpenLightboxUrl', '/two.jpg');
    player.run('fomsOpenLightboxUrl', '');
    document.querySelectorAll('img').forEach((photo) => { photo.removeAttribute('src'); photo.setAttribute('data-foms-lightbox-src', ''); });
    player.click('#a');
  }, GALLERY, (player) => player.bigViewer({ phone }));
});

test('주소로 연 사진은 받을 주소를 따로 둘 수 있고, 넘기면 사진 주소로 돌아간다', async () => {
  await same((player) => {
    player.run('fomsOpenLightboxUrl', '/one.jpg', { downloadUrl: '/down.jpg' });
    expect(player.part('[data-action="download"]').getAttribute('href')).toBe('/down.jpg');
    player.click('.foms-lightbox__nav--next');
    player.run('fomsMountLightboxes');
    player.key('Escape');
  });
});

test.each(['htmx:afterSwap', '이름으로 부름'])('나중에 온 사진도 묶는다: %s', async (how) => {
  await same((player) => {
    document.body.insertAdjacentHTML('beforeend', '<div data-foms-lightbox-gallery><img id="late" data-foms-lightbox-src="/late.jpg"></div>');
    player.click('#late');
    if (how === 'htmx:afterSwap') player.fire(document.body, how);
    else player.run('fomsMountLightboxes');
    player.click('#late');
    player.click('#a');
  });
  expect(document.querySelectorAll('.foms-lightbox')).toHaveLength(2);
});

test('옛 스크립트가 먼저 돌았으면 이름만 새로 내놓는다', async () => {
  await same((player) => {
    player.click('#a');
    player.fire(document.body, 'htmx:afterSwap');
    player.click('#a');
    player.run('fomsMountLightboxes');
    player.click('#a');
  }, GALLERY, () => { Object.assign(window, { __FOMS_LIGHTBOX_BOUND: true }); });
});

test('문서를 읽는 중이면 다 읽은 뒤에 묶는다', async () => {
  await same((player) => {
    player.click('#a');
    player.fire(document, 'DOMContentLoaded');
    player.click('#a');
  }, GALLERY, () => { vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading'); });
});
