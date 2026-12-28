/** 카드 크기를 바꾸고 기억하는 일과, 거르기를 바꾸면 바로 조회하는 일. */
import { expect, it, vi } from 'vitest';
import { GALLERY_ONLY, sameGallery, SIZE_KEY, tap } from './tablet-gallery-page';

const sizeButton = (size: string): string => `[data-foms-gallery-size="${size}"]`;

/** 카드 모음에 입힌 크기와 눌린 단추. */
function sizes(): { cards: string; on: (string | null)[]; pressed: (string | null)[] } {
  const buttons = Array.from(document.querySelectorAll('[data-foms-gallery-size]'));
  return {
    cards: document.querySelector('.foms-drawing-gallery')!.className,
    on: buttons.filter((button) => button.classList.contains('is-active')).map((button) => button.getAttribute('data-foms-gallery-size')),
    pressed: buttons.map((button) => button.getAttribute('aria-pressed')),
  };
}

const SMALL = { cards: 'foms-drawing-gallery is-size-sm', on: ['sm'], pressed: ['true', 'false', 'false'] };
const MIDDLE = { cards: 'foms-drawing-gallery is-size-md', on: ['md'], pressed: ['false', 'true', 'false'] };
const LARGE = { cards: 'foms-drawing-gallery is-size-lg', on: ['lg'], pressed: ['false', 'false', 'true'] };

it.each([
  ['기억해 둔 것이 없으면 보통', undefined, MIDDLE], ['작게', 'sm', SMALL], ['크게', 'lg', LARGE], ['빈 글이면 보통', '', MIDDLE],
  ['모르는 글이면 보통', 'LG', MIDDLE], ['묶음 이름이면 보통', '["sm"]', MIDDLE],
])('%s 크기로 연다', async (_, size, expected) => {
  await sameGallery(() => {
    expect(sizes()).toEqual(expected);
    expect(window.localStorage.getItem(SIZE_KEY)).toBe(size ?? null);
  }, { size });
});

it('누른 크기로 바꾸고 기억한다. 태블릿이 아니어도 된다', async () => {
  const { log } = await sameGallery(() => {
    tap(sizeButton('lg'));
    expect([sizes(), window.localStorage.getItem(SIZE_KEY)]).toEqual([LARGE, 'lg']);
    tap(sizeButton('sm'));
    expect([sizes(), window.localStorage.getItem(SIZE_KEY)]).toEqual([SMALL, 'sm']);
    tap(sizeButton('md'));
    expect([sizes(), window.localStorage.getItem(SIZE_KEY)]).toEqual([MIDDLE, 'md']);
  }, { tablet: { isTablet: false } });
  expect(log).toEqual([]);
});

it('모르는 크기를 적은 단추를 누르면 보통으로 바꾸고 기억한다', async () => {
  await sameGallery(() => {
    document.querySelector(sizeButton('sm'))!.setAttribute('data-foms-gallery-size', 'xl');
    tap(sizeButton('xl'));
    expect(sizes()).toMatchObject({ cards: 'foms-drawing-gallery is-size-md', on: ['md'] });
    expect(window.localStorage.getItem(SIZE_KEY)).toBe('md');
  }, { size: 'lg' });
});

it('단추 안쪽을 눌러도 바뀌고, 단추가 하던 일은 막는다', async () => {
  await sameGallery(() => {
    const inside = document.createElement('i');
    document.querySelector(sizeButton('lg'))!.append(inside);
    const event = new MouseEvent('click', { bubbles: true, cancelable: true });
    inside.dispatchEvent(event);
    expect(event.defaultPrevented).toBe(true);
    expect(sizes().on).toEqual(['lg']);
  });
});

it('저장소를 막아 둔 브라우저에서는 보통으로 열고, 누른 크기는 지금 화면에만 쓴다', async () => {
  const { log } = await sameGallery((tab) => {
    expect(sizes()).toEqual(MIDDLE);
    tap(sizeButton('lg'));
    expect(sizes()).toEqual(LARGE);
    tab.announce();
    expect(sizes()).toEqual(MIDDLE);
  }, {
    before: () => {
      vi.spyOn(window, 'localStorage', 'get').mockImplementation(() => { throw new DOMException('막힘', 'SecurityError'); });
    },
  });
  expect(log).toEqual([]);
});

it('화면을 갈아 끼우면 기억한 크기를 새 카드 모음에 입힌다', async () => {
  await sameGallery(async (tab) => {
    tap(sizeButton('lg'));
    tab.leaveList();
    tab.showList();
    window.localStorage.setItem(SIZE_KEY, 'sm');
    expect(sizes().cards).toBe('foms-drawing-gallery');
    tab.announce();
    expect(sizes()).toEqual(SMALL);
    await tab.run();
    expect(sizes()).toEqual(SMALL);
  });
});

it('카드 모음이 없어도 단추에는 크기를 표시한다', async () => {
  await sameGallery(() => {
    tap(sizeButton('lg'));
    expect(document.querySelector('.is-active')!.textContent).toBe('크게');
  }, { ...GALLERY_ONLY, page: () => '<button data-foms-gallery-size="lg">크게</button>' });
});

function change(selector: string): void {
  document.querySelector(selector)!.dispatchEvent(new Event('change', { bubbles: true }));
}

it('차례와 거르기를 바꾸면 바로 조회하고, 찾는 글은 기다린다', async () => {
  const { log } = await sameGallery(() => {
    change('.foms-drawing-workshop__sort');
    change('[name="dday3"]');
    change('[name="pending"]');
    change('.foms-drawing-workshop__search');
  });
  expect(log).toEqual(['조회 true', '조회 true', '조회 true']);
});

it('폼 바깥에 있는 거르기는 바꿔도 조회하지 않는다', async () => {
  const { log } = await sameGallery(() => { change('input'); }, { ...GALLERY_ONLY, page: () => '<input class="foms-drawing-workshop__autofilter">' });
  expect(log).toEqual([]);
});

it('문서를 읽는 중이면 다 읽은 뒤에 크기를 입힌다', async () => {
  await sameGallery(() => {
    expect(sizes().cards).toBe('foms-drawing-gallery');
    vi.spyOn(document, 'readyState', 'get').mockReturnValue('interactive');
    document.dispatchEvent(new Event('DOMContentLoaded'));
    expect(sizes()).toEqual(LARGE);
  }, { size: 'lg', before: () => { vi.spyOn(document, 'readyState', 'get').mockReturnValue('loading'); } });
});
