import { afterEach, beforeEach, expect, test, vi } from 'vitest';
import { clear, page, sameAsOld, type Player, type Spot } from './viewer_player';

const photos = (count: number): object[] => Array.from({ length: count }, (_, i) => ({ view_url: `/api/files/view/orders/${i}.jpg`, filename: `${i}.jpg` }));
const MIXED = [{ url: '/a.jpg' }, { url: '/b.mp4?t=1', name: '설치 영상' }, { url: '/stream/3', filename: '3.WEBM' }, { url: '/d.jpg' }];
const MIDDLE: Spot = [205, 442];
const CORNER: Spot = [100, 300];
const image = (): HTMLImageElement => document.getElementById('global-viewer-image') as HTMLImageElement;
const viewer = (): HTMLElement => document.getElementById('global-image-viewer') as HTMLElement;
const scaleNow = (): number => Number(/scale\(([\d.]+)\)/.exec(image().style.transform)?.[1]);
const onTouchTop = (player: Player): void => { player.open(photos(4), 1); };

beforeEach(() => { vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout', 'Date'] }); });
afterEach(() => {
  clear();
  vi.useRealTimers();
});

test('열고 넘기고 닫는다', async () => {
  await sameAsOld((player) => {
    player.open(photos(12), 5);
    expect(image().getAttribute('src')).toBe('/api/files/view/orders/5.jpg');
    expect(viewer().querySelectorAll('#global-viewer-stage img')).toHaveLength(6);
    for (let i = 0; i < 8; i += 1) player.click('next');
    expect(page.GlobalImageViewer.getIndex()).toBe(11);
    for (let i = 0; i < 12; i += 1) player.click('prev');
    expect(page.GlobalImageViewer.getIndex()).toBe(0);
    player.click('close');
    expect(viewer().style.display).toBe('none');
    expect(document.getElementById('outside')).toBeNull();
    player.click('next');
    player.open(photos(2), 1);
    player.click('image');
    player.click('stage');
    player.open(photos(2));
    player.click('backdrop');
    expect(viewer().getAttribute('aria-hidden')).toBe('true');
  });
});

test('연 채로 다른 목록을 열면 앞의 그림을 모두 버린다', async () => {
  await sameAsOld((player) => {
    player.open(photos(5), 2);
    player.open([{ url: '/only.jpg' }]);
    expect(Array.from(viewer().querySelectorAll('img'), (node) => node.getAttribute('src'))).toEqual([null, '/only.jpg']);
    expect(viewer().classList.contains('single-file')).toBe(true);
    player.key('ArrowRight');
    player.open(photos(3), 99);
    player.open(photos(3), -4);
    player.open(photos(3), '2');
    player.open(photos(3), null);
    player.open(photos(3), NaN);
  });
});

test('덧붙인 글과 단추는 닫을 때 지운다', async () => {
  await sameAsOld((player) => {
    player.open(photos(1));
    player.part('footer').innerHTML = '<div id="global-viewer-completion-extra">확인</div><button data-viewer-extra="bar">확정</button><i>남는 것</i>';
    player.close();
    expect(player.part('footer').textContent).toBe('남는 것');
  });
});

test('보여 줄 것이 없으면 열지 않는다', async () => {
  await sameAsOld((player) => {
    for (const files of [null, undefined, [], [{}], [{ filename: '주소 없음' }]]) player.open(files);
    expect(viewer().style.display).not.toBe('flex');
    player.open(photos(2));
    player.open([{}]);
  });
  expect(window.alert).toHaveBeenLastCalledWith('표시할 이미지가 없습니다.');
});

test('닫힌 창은 키보드와 화면 크기 변화에 움직이지 않는다', async () => {
  await sameAsOld((player) => {
    for (const key of ['Escape', 'ArrowLeft', 'ArrowRight']) player.key(key);
    player.fire(window, 'resize');
    expect(player.part('prev').style.left).toBe('');
    expect(document.getElementById('outside')).not.toBeNull();
    player.open(photos(3), 1);
    player.part('prev').style.left = '1px';
    player.fire(window, 'resize');
    expect(player.part('prev').style.left).toBe('24px');
    for (const key of ['ArrowLeft', 'ArrowRight', 'ArrowRight', 'Enter', 'Escape', 'ArrowLeft']) player.key(key);
    player.part('prev').style.left = '1px';
    player.fire(window, 'resize');
    expect(player.part('prev').style.left).toBe('1px');
  });
});

test('사진과 영상을 섞어 넘긴다', async () => {
  await sameAsOld((player) => {
    player.open(MIXED, 0);
    for (const step of ['next', 'next', 'next', 'prev', 'prev', 'prev']) player.click(step);
    player.click('next');
    expect(player.part('video').style.display).toBe('block');
    player.close();
    player.open(MIXED, 2);
    player.close();
  });
});

test('파일 주소를 다듬는다', async () => {
  const signed = 'https://foms.r2.cloudflarestorage.com/orders/1.jpg?X-Amz-Signature=ab';
  const files = [
    { key: '주문/1 번.jpg', view_url: signed, download_url: signed },
    { storage_key: 'a/b.jpg' },
    { key: 7 },
    { view_url: signed },
    { url: 'https://cdn.example.com/x.jpg?Signature=1', download_url: '/api/files/download/%EA%B0%80/100%.jpg?x=1#y' },
    { url: `${window.location.origin}/api/files/view/a%20b.jpg?Signature=2` },
    { url: 'http://[', key: 'c.jpg' },
    { url: '/plain.jpg', download_url: 'https://cdn.example.com/x.jpg', key: 'c.jpg' },
    { url: 'blob:abc', filename: '' },
  ];
  const seen: string[] = [];
  await sameAsOld((player) => {
    files.forEach((_file, index) => {
      player.open(files, index);
      seen.push(image().getAttribute('src') ?? '', player.part('download').getAttribute('href') ?? '없음', image().alt);
    });
  });
  const half = seen.length / 2;
  expect(seen.slice(half)).toEqual(seen.slice(0, half));
  expect(seen.slice(0, 2)).toEqual(['/api/files/view/%EC%A3%BC%EB%AC%B8/1%20%EB%B2%88.jpg', '/api/files/download/%EC%A3%BC%EB%AC%B8/1%20%EB%B2%88.jpg']);
});

test.each(['1', '0.8', '1.3'])('휠로 키우고 끌어서 옮긴다 — 화면 크기 %s', async (zoom) => {
  await sameAsOld((player) => {
    document.documentElement.setAttribute('data-foms-ui-zoom', zoom);
    player.open(photos(3), 1);
    player.mouse(image(), 'mousedown', MIDDLE);
    player.mouse(window, 'mousemove', [300, 500]);
    player.mouse(window, 'mouseup', [300, 500]);
    for (let i = 0; i < 25; i += 1) player.mouse(image(), 'wheel', CORNER, -1);
    expect(scaleNow()).toBe(5);
    player.mouse(image(), 'mousedown', CORNER);
    player.mouse(window, 'mousemove', [180, 390]);
    player.mouse(window, 'mousemove', [9000, -9000]);
    player.mouse(window, 'mouseup', [0, 0]);
    player.mouse(window, 'mousemove', [0, 0]);
    for (let i = 0; i < 25; i += 1) player.mouse(image(), 'wheel', [300, 700], 1);
    expect(scaleNow()).toBe(1);
    player.mouse(image(), 'wheel', CORNER, -1);
    player.click('next');
    expect(scaleNow()).toBe(1);
  });
});

test('아직 그려지지 않은 사진은 화면에서 잰 크기로 막는다', async () => {
  await sameAsOld((player) => {
    player.photo = { width: 0, height: 0 };
    player.open(photos(1));
    for (let i = 0; i < 8; i += 1) player.mouse(image(), 'wheel', [10, 20], -1);
    player.mouse(image(), 'mousedown', [0, 0]);
    player.mouse(window, 'mousemove', [9000, 9000]);
  });
});

test('마우스를 올리면 화살표가 보이고, 사진이 다 오면 화살표 자리를 잡는다', async () => {
  await sameAsOld((player) => {
    player.open(photos(3), 1);
    player.fire(viewer(), 'mousemove');
    player.fire(viewer(), 'mouseleave');
    player.part('next').style.right = '1px';
    player.fire(image(), 'load');
    expect(player.part('next').style.right).toBe('24px');
  });
});

test.each<[string, Spot, number, number]>([
  ['길게 왼쪽', [140, 440], 400, 2], ['길게 오른쪽', [270, 440], 400, 0], ['딱 56', [149, 442], 400, 1], ['57', [148, 442], 400, 2],
  ['비스듬히', [125, 510], 400, 1], ['짧고 빠르게', [174, 442], 249, 2], ['짧고 느리게', [174, 442], 250, 1], ['딱 30', [175, 442], 100, 1],
  ['빠르지만 세로로', [170, 480], 100, 1],
])('밀어서 넘긴다 — %s', async (_name, to, ms, index) => {
  await sameAsOld((player) => {
    onTouchTop(player);
    player.swipe(MIDDLE, to, ms);
    expect(page.GlobalImageViewer.getIndex()).toBe(index);
  });
});

test('끊긴 손짓은 사진을 넘기지 않는다', async () => {
  await sameAsOld((player) => {
    onTouchTop(player);
    player.touch('start', [MIDDLE]);
    player.touch('move', [[50, 442]]);
    player.touch('cancel', []);
    player.touch('end', [], [[50, 442]]);
    expect(page.GlobalImageViewer.getIndex()).toBe(1);
    player.pinch(CORNER, 60, 62);
    player.touch('cancel', []);
    player.pinch(CORNER, 60, 180);
    player.touch('cancel', []);
    expect(scaleNow()).toBe(3);
  });
});

test('두 번 두드리면 키우고 다시 두드리면 되돌린다', async () => {
  await sameAsOld((player) => {
    onTouchTop(player);
    player.tap(CORNER);
    player.pass(299);
    player.tap([139, 339]);
    expect(scaleNow()).toBe(2.5);
    expect(image().style.transition).toBe('transform 0.22s ease');
    player.pass(239);
    player.pass(1);
    expect(image().style.transition).toBe('');
    player.pass(400);
    player.tap(CORNER);
    player.pass(50);
    player.tap(CORNER);
    expect(scaleNow()).toBe(1);
    player.pass(50);
    player.tap(CORNER);
    expect(scaleNow()).toBe(1);
  });
});

test.each<[string, (player: Player) => void]>([
  ['300ms 뒤', (player) => { player.tap(CORNER); player.pass(300); player.tap(CORNER); }],
  ['40px 떨어진 곳', (player) => { player.tap(CORNER); player.tap([140, 300]); }],
  ['오래 누름', (player) => { player.tap(CORNER); player.touch('start', [CORNER]); player.pass(250); player.touch('end', [], [CORNER]); }],
  ['누른 채 20px 움직임', (player) => { player.tap(CORNER); player.touch('start', [CORNER]); player.touch('end', [], [[100, 320]]); }],
  ['뗀 손가락을 모름', (player) => { player.tap(CORNER); player.touch('start', [CORNER]); player.touch('end', [], []); }],
])('두 번 두드린 것으로 보지 않는다 — %s', async (_name, act) => {
  await sameAsOld((player) => {
    onTouchTop(player);
    act(player);
    expect(scaleNow()).toBe(1);
  });
});

test.each(['1', '0.7'])('두 손가락으로 키우고 옮긴다 — 화면 크기 %s', async (zoom) => {
  await sameAsOld((player) => {
    document.documentElement.setAttribute('data-foms-ui-zoom', zoom);
    onTouchTop(player);
    player.pinch(CORNER, 60, 180);
    expect(scaleNow()).toBe(3);
    player.touch('move', [[120, 330], [300, 330]]);
    player.touch('end', []);
    expect(image().style.transition).toBe('transform 0.18s ease');
    player.pass(199);
    player.pass(1);
    expect(image().style.transition).toBe('');
    player.pinch(MIDDLE, 100, 300, [260, 500]);
    expect(scaleNow()).toBe(5);
    player.touch('end', [[200, 442]], [[300, 442]]);
    expect(image().style.transition).toBe('none');
    player.touch('move', [[260, 480]]);
    player.touch('move', [[4000, 4000]]);
    player.touch('end', []);
    player.pinch(MIDDLE, 300, 10);
    expect(scaleNow()).toBe(1);
    player.touch('end', []);
  });
});

test('손가락 수가 바뀌어도 이어진다', async () => {
  await sameAsOld((player) => {
    onTouchTop(player);
    player.touch('start', [MIDDLE, CORNER, [1, 1]]);
    player.touch('move', [MIDDLE, CORNER, [1, 1]]);
    player.pinch(CORNER, 60, 63);
    player.touch('end', [CORNER], [MIDDLE]);
    expect(scaleNow()).toBe(1);
    player.pinch(CORNER, 0, 90);
    player.touch('end', [CORNER, MIDDLE], [[1, 1]]);
    player.touch('move', [CORNER]);
    player.touch('start', [CORNER]);
    player.touch('end', []);
    player.pinch(CORNER, 60, 120);
    player.touch('move', [CORNER]);
    player.touch('start', [CORNER]);
    player.touch('move', [[130, 330]]);
    player.touch('end', []);
    player.pass(300);
    player.touch('start', [CORNER]);
    player.touch('move', [[160, 360]]);
    player.touch('end', [CORNER], [MIDDLE]);
    player.touch('end', []);
    player.touch('move', [CORNER]);
    player.touch('move', [[90, 280]]);
    player.touch('end', []);
    expect(page.GlobalImageViewer.getIndex()).toBe(1);
  });
});

test('부드럽게 바뀌는 사이에 다시 짚으면 그 손짓을 건드리지 않는다', async () => {
  await sameAsOld((player) => {
    onTouchTop(player);
    player.tap(CORNER);
    player.tap(CORNER);
    player.touch('start', [CORNER]);
    player.pass(240);
    expect(image().style.transition).toBe('none');
    player.touch('end', []);
    player.pinch(CORNER, 60, 90);
    player.touch('end', []);
    player.pinch(CORNER, 60, 90);
    player.pass(200);
    expect(image().style.transition).toBe('none');
  });
});

test('막을 수 없는 움직임은 막지 않는다', async () => {
  await sameAsOld((player) => {
    onTouchTop(player);
    player.touch('start', [MIDDLE]);
    const move = Object.assign(new Event('touchmove', { cancelable: false }), { touches: [{ clientX: 100, clientY: 442 }] });
    const prevent = vi.spyOn(move, 'preventDefault');
    player.part('stage').dispatchEvent(move);
    expect(prevent).not.toHaveBeenCalled();
    player.touch('end', [], [[100, 442]]);
  });
});

test('여러 번 준비해도 단추는 한 번만 묶인다', async () => {
  await sameAsOld((player) => {
    for (let i = 0; i < 3; i += 1) page.GlobalImageViewer.init();
    player.open(photos(5));
    player.click('next');
    expect(page.GlobalImageViewer.getIndex()).toBe(1);
  });
});

test('창이 없는 화면에서는 닫기가 아무 일도 하지 않고, 창이 생기면 그때 묶는다', async () => {
  let root = document.body;
  await sameAsOld((player) => {
    player.close();
    expect(() => page.GlobalImageViewer.open(photos(1))).toThrow();
    document.body.append(root);
    player.open(photos(2));
    player.click('next');
    expect(page.GlobalImageViewer.getIndex()).toBe(1);
  }, () => {
    root = viewer();
    root.remove();
  });
});

test('휴대폰과 터치 기기에서만 이 창으로 보라고 알려 준다', async () => {
  for (const touchDevice of [true, false]) {
    await sameAsOld((player) => {
      player.touchDevice = touchDevice;
      expect(page.fomsIsMobileImageViewer()).toBe(touchDevice);
    });
  }
});

const THUMBS = `<div id="thumbs">
  <img data-storage-key="가/1 번.jpg"><img data-storage-key="b.jpg" src=""><img data-storage-key="c.jpg" src="/mine.jpg">
  <img data-storage-key="d.jpg" src="https://x.r2.cloudflarestorage.com/d.jpg"><img data-storage-key="e.jpg" src="/e?a=1&X-Amz-Signature=2">
  <img data-storage-key="" src="/f?Signature=2"><img src="/g?Signature=2">
  <img data-storage-key="h.jpg" src="/h?Signature=2" data-foms-erp-attachment-view-url="/view/h"></div><img id="alone" data-storage-key="i.jpg">`;

test('작은 그림의 끊길 주소를 앱 주소로 바꾼다', async () => {
  const add = (): void => { document.body.insertAdjacentHTML('beforeend', THUMBS); };
  await sameAsOld((player) => {
    const sources = Array.from(document.querySelectorAll('#thumbs img'), (node) => node.getAttribute('src'));
    expect(sources).toEqual(['/api/files/view/%EA%B0%80/1%20%EB%B2%88.jpg', '/api/files/view/b.jpg', '/mine.jpg', '/api/files/view/d.jpg',
      '/api/files/view/e.jpg', '/f?Signature=2', '/g?Signature=2', '/view/h']);
    for (const container of [document.getElementById('thumbs'), null, undefined, document, '#thumbs']) {
      document.getElementById('thumbs')?.remove();
      document.getElementById('alone')?.remove();
      add();
      page.erpReplaceThumbnailsWithPresigned(container === null ? null : container instanceof Element ? document.getElementById('thumbs') : container);
      player.note('바꿈');
    }
  }, add);
});
