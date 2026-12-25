/** 공지 사진 줄과 사진 창. 옛 파일과 새 파일에 같은 일을 시키고 화면 · 초점 · 삼킨 키가 같은지 본다. */
import { afterEach, expect, it, vi } from 'vitest';
import galleryText from '../../../static/js/foms/foms-notice-gallery.js?raw';
import zoomText from '../../../static/js/foms/foms-notice-gallery-zoom.js?raw';

interface Gallery {
  render(box: Element | null, list: unknown): void;
  open(list: unknown, start?: number, from?: Element | null): void;
  close(): void;
  isOpen(): boolean;
}

type Page = Window & { FomsNoticeGallery?: Gallery; FomsNoticeGalleryZoom?: unknown };

const page = window as unknown as Page;
const PHOTOS = [
  { url: '/files/a.jpg', thumb_url: '/files/a_s.jpg', name: '거실.jpg' },
  { url: '/files/b.jpg', thumb_url: '/files/b_s.jpg', name: '' },
  { url: '/files/c.jpg', name: '안방 <b>.jpg' },
];
const MARKUP = `<button id="other">다른 단추</button><div id="popup"><button id="ok">확인</button><div id="drawn" data-foms-notice-images hidden></div></div>
  <div id="served" data-foms-notice-images><button data-foms-notice-thumb data-index="1"><img></button><button data-foms-notice-thumb><img></button></div>
  <button id="lost" data-foms-notice-thumb></button>`;

/** 큰 사진을 받는 일. 시험이 끝낼 때를 정한다. */
class Loader {
  static made: Loader[] = [];
  onload = (): void => undefined;
  onerror = (): void => undefined;
  src = '';
  constructor() { Loader.made.push(this); }
}

/** 옛것이나 새것 하나를 실은 문서. */
class Player {
  readonly log: unknown[] = [];

  get gallery(): Gallery { return page.FomsNoticeGallery!; }

  find(selector: string): HTMLElement {
    const node = document.querySelector<HTMLElement>(selector);
    if (!node) throw new Error(`${selector} 이(가) 없습니다.`);
    return node;
  }

  /** 지금 화면을 적어 둔다. */
  note(word = ''): this {
    const at = document.activeElement;
    this.log.push([word, document.body.innerHTML, at?.className || at?.id, document.documentElement.className, this.gallery.isOpen(), Loader.made.map((loader) => loader.src)]);
    return this;
  }

  click(selector: string): this {
    const event = new MouseEvent('click', { bubbles: true, cancelable: true });
    this.find(selector).dispatchEvent(event);
    return this.note(`${selector} 누름 ${event.defaultPrevented}`);
  }

  key(key: string, shiftKey = false): this {
    const event = new KeyboardEvent('keydown', { key, shiftKey, bubbles: true, cancelable: true });
    (document.activeElement ?? document.body).dispatchEvent(event);
    return this.note(`${key} ${shiftKey} ${event.defaultPrevented}`);
  }

  focus(selector: string): this {
    this.find(selector).focus();
    return this.note(`${selector} 초점`);
  }

  load(at: number, result: 'onload' | 'onerror'): this {
    Loader.made[at]![result]();
    return this.note(result);
  }
}

type Script = (player: Player) => void;

async function loadOld(): Promise<void> {
  new Function(zoomText)();
  new Function(galleryText)();
}

async function loadNew(): Promise<void> {
  vi.resetModules();
  await import('../../../frontend/notice_board/main');
}

let undo: (() => void)[] = [];

/** 문서와 window 에 단 이벤트를 적어 두었다가 떼어, 앞서 실은 것이 다음 것에 섞이지 않게 한다. */
function trackListeners(): void {
  for (const target of [window, document]) {
    const original = target.addEventListener;
    const add = original.bind(target) as Window['addEventListener'];
    target.addEventListener = ((type: string, listener: EventListener, options?: boolean) => {
      add(type, listener, options);
      undo.push(() => target.removeEventListener(type, listener, options));
    }) as typeof target.addEventListener;
    undo.push(() => { target.addEventListener = original; });
  }
}

function clear(): void {
  undo.reverse().forEach((act) => act());
  undo = [];
  delete page.FomsNoticeGallery;
  delete page.FomsNoticeGalleryZoom;
  document.body.innerHTML = '';
  document.documentElement.className = '';
  Loader.made = [];
}

afterEach(() => {
  clear();
  vi.unstubAllGlobals();
});

async function play(load: () => Promise<void>, script: Script): Promise<Player> {
  clear();
  trackListeners();
  vi.stubGlobal('Image', Loader);
  document.body.innerHTML = MARKUP;
  document.getElementById('served')?.setAttribute('data-images', JSON.stringify(PHOTOS));
  await load();
  const player = new Player();
  // 공지 창처럼 document 에서 먼저 잡는 쪽에 무엇이 내려오는지 적는다.
  for (const type of ['keydown', 'focusin']) {
    document.addEventListener(type, () => { player.log.push(`아래로 내려온 ${type}`); }, true);
  }
  script(player);
  return player;
}

/** 옛것과 새것에 같은 일을 시켜 적힌 것이 모두 같은지 보고, 새것을 돌려준다. */
async function same(script: Script): Promise<Player> {
  const old = await play(loadOld, script);
  const now = await play(loadNew, script);
  expect(now.log).toEqual(old.log);
  return now;
}

const count = (): string | null | undefined => document.querySelector('.foms-notice-gallery__count')?.textContent;

it('받은 사진으로 작은 사진 줄을 그리고, 다시 그리면 바꾼다', async () => {
  const now = await same((player) => {
    const box = player.find('#drawn');
    player.gallery.render(null, PHOTOS);
    player.gallery.render(box, PHOTOS);
    player.note().click('#drawn button:nth-child(3) img');
    player.gallery.close();
    player.gallery.render(box, []);
    player.note();
    player.gallery.render(box, PHOTOS.slice(0, 2));
    player.note();
  });
  expect(now.find('#drawn').querySelectorAll('[data-foms-notice-thumb]')).toHaveLength(2);
  expect(now.find('#drawn button').getAttribute('aria-label')).toBe('사진 1 / 2 크게 보기');
});

it('다른 사이트나 자바스크립트 주소가 든 사진은 버린다', async () => {
  const bad = [null, { url: 'javascript:1' }, { url: '//evil.test/a' }, { url: 'https://evil.test/a' }, { url: '/a', thumb_url: '//evil.test/b' }, { url: 3 }];
  const now = await same((player) => {
    for (const list of [[...bad, ...PHOTOS], bad, null, 'a', {}]) {
      player.gallery.render(player.find('#drawn'), list);
      player.note();
    }
    player.gallery.open(bad);
    player.note();
  });
  expect(now.gallery.isOpen()).toBe(false);
});

it('서버가 그린 줄에서 누른 사진부터 연다', async () => {
  const now = await same((player) => {
    player.click('#served button img').click('.foms-notice-gallery__close');
    player.click('#served button:nth-child(2)');
  });
  expect(count()).toBe('1 / 3');
  expect(now.gallery.isOpen()).toBe(true);
});

it('사진 목록이 없거나 깨졌으면 열지 않는다', async () => {
  for (const text of [null, '', '  ', '{깨짐', '{}']) {
    const now = await same((player) => {
      const box = player.find('#served');
      if (text === null) box.removeAttribute('data-images');
      else box.setAttribute('data-images', text);
      player.click('#served button').click('#lost').click('#other');
    });
    expect(now.gallery.isOpen()).toBe(false);
  }
});

it('단추와 화살표로 넘기고 끝에서 멈춘다', async () => {
  await same((player) => {
    player.gallery.open(PHOTOS, 1);
    player.note().click('.foms-notice-gallery__nav--next').key('ArrowRight').key('ArrowLeft');
    player.click('.foms-notice-gallery__nav--prev').key('ArrowLeft');
  });
  expect(count()).toBe('1 / 3');
});

it('시작 번호가 벗어나면 끝 사진을 보여 주고, 한 장일 때만 넘기는 단추를 숨긴다', async () => {
  await same((player) => {
    for (const start of [9, -3, Number.NaN, undefined]) {
      player.gallery.open(PHOTOS, start);
      player.note();
    }
    player.gallery.open(PHOTOS.slice(0, 2));
    player.note();
    player.gallery.open(PHOTOS.slice(0, 1));
    player.note().key('Tab').key('Tab', true);
  });
  expect(count()).toBe('');
});

it('큰 사진을 다 받으면 바꾸고, 그사이 넘긴 사진은 바꾸지 않는다', async () => {
  const now = await same((player) => {
    player.gallery.open(PHOTOS);
    player.key('ArrowRight').load(0, 'onload').load(1, 'onload').key('ArrowRight').load(2, 'onerror');
    player.gallery.close();
    player.load(2, 'onload');
  });
  expect(now.find('.foms-notice-gallery__img').hasAttribute('src')).toBe(false);
});

it('X · 바깥 · Esc 로 닫고 누른 사진으로 초점을 돌려준다', async () => {
  const now = await same((player) => {
    for (const close of [() => player.click('.foms-notice-gallery__close'), () => player.click('.foms-notice-gallery__backdrop'),
      () => player.click('.foms-notice-gallery__stage'), () => player.key('Escape'), () => player.key('Esc')]) {
      player.click('#served button');
      close();
      player.gallery.close();
      player.note();
    }
  });
  expect(document.activeElement).toBe(now.find('#served button'));
});

it('돌려줄 단추가 사라졌으면 초점을 옮기지 않는다', async () => {
  await same((player) => {
    player.click('#served button');
    player.find('#served').remove();
    player.gallery.close();
    player.focus('#other');
    player.gallery.open(PHOTOS);
    player.gallery.close();
    player.note();
  });
  expect(document.activeElement?.id).toBe('other');
});

it('Tab 은 쓸 수 있는 단추 사이에서만 돈다', async () => {
  await same((player) => {
    player.gallery.open(PHOTOS);
    player.note().key('Tab').key('Tab').key('Tab', true).key('ArrowRight');
    for (let i = 0; i < 4; i += 1) player.key('Tab');
    for (let i = 0; i < 4; i += 1) player.key('Tab', true);
    (document.activeElement as HTMLElement).blur();
    player.note().key('Tab');
  });
});

it('열려 있는 동안 키와 초점을 아래 공지 창에 내려보내지 않는다', async () => {
  const now = await same((player) => {
    player.key('a').focus('#ok');
    player.gallery.open(PHOTOS);
    player.key('a').focus('#ok').focus('.foms-notice-gallery__nav--next');
    player.gallery.close();
    player.key('a');
  });
  expect(now.log.filter((line) => line === '아래로 내려온 keydown')).toHaveLength(2);
});

it('더 위에 긴급 창이나 도면 확인창이 있으면 키와 초점을 넘겨준다', async () => {
  for (const higher of ['<div id="foms-urgent-alert"></div>', '<div class="foms-drawing-alert"></div>', '<div class="foms-drawing-alert" hidden></div>']) {
    const now = await same((player) => {
      player.gallery.open(PHOTOS);
      document.body.insertAdjacentHTML('beforeend', higher);
      player.focus('#ok').key('ArrowRight').key('Escape');
    });
    expect(now.gallery.isOpen()).toBe(!higher.includes('hidden'));
  }
});

it('사진을 옆으로 밀면 넘기고, 닫거나 넘기면 확대를 푼다', async () => {
  await same((player) => {
    const touch = (type: string, x: number, isLast = false): void => {
      const event = new Event(type, { bubbles: true, cancelable: true });
      const finger = [{ clientX: x, clientY: 100 }];
      Object.defineProperties(event, { touches: { value: isLast ? [] : finger }, changedTouches: { value: finger } });
      player.find('.foms-notice-gallery__img').dispatchEvent(event);
    };
    player.gallery.open(PHOTOS);
    touch('touchstart', 200);
    touch('touchmove', 100);
    touch('touchend', 100, true);
    player.note().click('.foms-notice-gallery__img').key('ArrowRight').click('.foms-notice-gallery__img').key('Escape');
  });
  expect(count()).toBe('3 / 3');
});

it('옛 사진 창이 먼저 실려 있으면 새것은 돌지 않아 한 번만 연다', async () => {
  const now = await play(async () => { await loadOld(); await loadNew(); }, (player) => player.click('#served button'));
  expect(document.querySelectorAll('[data-foms-notice-gallery]')).toHaveLength(1);
  expect(now.gallery.isOpen()).toBe(true);
});

it('새 사진 창이 먼저 실려 있으면 뒤에 실린 옛것이 돌지 않는다', async () => {
  await play(async () => { await loadNew(); await loadOld(); }, (player) => player.click('#served button'));
  expect(document.querySelectorAll('[data-foms-notice-gallery]')).toHaveLength(1);
});

it('새 코드가 그린 사진 줄은 옛 사진 창으로도 열린다', async () => {
  await play(loadOld, () => undefined);
  const box = document.getElementById('drawn');
  const { render } = await import('../../../frontend/notice_board/gallery');
  render(box, PHOTOS);
  box?.querySelector<HTMLElement>('button:nth-child(2)')?.click();
  expect(count()).toBe('2 / 3');
});
