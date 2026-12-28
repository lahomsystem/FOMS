/** 카드를 길게 눌러 고르기를 켜는 일. 옛 스크립트와 새 엔트리를 똑같이 눌러 견준다. */
import { expect, it, vi } from 'vitest';
import { BAR_CLEAR, cardOf, GALLERY_ONLY, longPress, markStyled, picked, pointer, sameGallery, tap, touch } from './tablet-gallery-page';

const HOME = '/erp/drawing-workbench';
const NOTHING = { cards: [], boxes: [], bar: null };
const ONE = { cards: ['1'], boxes: ['1'], bar: '1건 선택됨' };

it('0.5초를 누르면 그 카드를 고르고, 손을 뗄 때 따라오는 누름은 버린다', async () => {
  const { log } = await sameGallery(() => {
    pointer('down', cardOf(1));
    vi.advanceTimersByTime(499);
    expect(picked()).toEqual(NOTHING);
    vi.advanceTimersByTime(1);
    expect(picked()).toEqual(ONE);
    pointer('up', cardOf(1));
    tap(cardOf(1));
    expect(picked()).toEqual(ONE);
  });
  expect(log).toEqual([]);
});

it('고르는 동안 카드를 누르면 고르거나 빼고, 시트는 열리지 않는다', async () => {
  const { log } = await sameGallery(() => {
    longPress(cardOf(1));
    touch(`${cardOf(3)} .foms-drawing-gallery-card__name`);
    expect(picked()).toEqual({ cards: ['1', '3'], boxes: ['1', '3'], bar: '2건 선택됨' });
    touch(cardOf(1));
    expect(picked()).toEqual({ cards: ['3'], boxes: ['3'], bar: '1건 선택됨' });
    touch(cardOf(3));
    expect(picked()).toEqual({ cards: [], boxes: [], bar: '0건 선택됨' });
  });
  expect(log).toEqual([]);
});

it('고르는 동안 누른 카드는 링크도 막고, 관리 시트를 여는 스크립트에도 알리지 않는다', async () => {
  const press = (): boolean => !document.querySelector(cardOf(2))!.dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true }));
  const { log } = await sameGallery((tab) => {
    document.addEventListener('click', () => { tab.log.push('시트'); });
    pointer('down', cardOf(1));
    vi.advanceTimersByTime(500);
    expect([press(), press()]).toEqual([true, true]);
    expect(picked().cards).toEqual(['1', '2']);
  });
  expect(log).toEqual([]);
});

it('길게 누른 뒤 고르기가 꺼졌어도 따라오는 누름은 한 번 버린다', async () => {
  const { log } = await sameGallery((_, tablet) => {
    pointer('down', cardOf(1));
    vi.advanceTimersByTime(500);
    tablet.turn(false);
    tablet.turn(true);
    tap(cardOf(1));
    expect(picked()).toEqual(NOTHING);
    tap(cardOf(1));
  });
  expect(log).toEqual([`링크 ${HOME}/1`]);
});

it('이미 고른 카드를 길게 눌러도 그대로 골라 둔다', async () => {
  await sameGallery(() => {
    longPress(cardOf(1));
    longPress(cardOf(1));
    expect(picked()).toEqual(ONE);
  });
});

it('짧게 누르거나, 고르기를 끈 뒤 누르면 여느 때처럼 링크가 눌린다', async () => {
  const { log } = await sameGallery(() => {
    longPress(cardOf(1), { ms: 499 });
    longPress(cardOf(1));
    tap(BAR_CLEAR);
    touch(cardOf(2));
    vi.advanceTimersByTime(1000);
    expect(picked()).toEqual(NOTHING);
  });
  expect(log).toEqual([`링크 ${HOME}/1`, `링크 ${HOME}/2`]);
});

it.each([['clientX', 111], ['clientX', 89], ['clientY', 111], ['clientY', 89]])('손가락이 10픽셀 넘게 움직이면 길게 누르기를 그만둔다(%s %i)', async (axis, to) => {
  await sameGallery(() => {
    pointer('down', cardOf(1));
    pointer('move', cardOf(1), { [axis]: to });
    vi.advanceTimersByTime(500);
    expect(picked()).toEqual(NOTHING);
  });
});

it('10픽셀까지는 움직여도 길게 누른 것으로 친다', async () => {
  await sameGallery(() => {
    pointer('move', cardOf(1));
    pointer('down', cardOf(1));
    pointer('move', cardOf(1), { clientX: 110, clientY: 90 });
    vi.advanceTimersByTime(500);
    expect(picked()).toEqual(ONE);
  });
});

it.each(['up', 'cancel'])('0.5초가 되기 전에 pointer%s 이 오면 고르지 않는다', async (name) => {
  await sameGallery(() => {
    pointer('down', cardOf(1));
    pointer(name, 'body');
    vi.advanceTimersByTime(500);
    expect(picked()).toEqual(NOTHING);
  });
});

it('누르는 사이 다른 카드를 또 누르면 나중 카드만 그때부터 센다', async () => {
  await sameGallery(() => {
    pointer('down', cardOf(1));
    vi.advanceTimersByTime(400);
    pointer('down', cardOf(2));
    vi.advanceTimersByTime(499);
    expect(picked()).toEqual(NOTHING);
    vi.advanceTimersByTime(1);
    expect(picked().cards).toEqual(['2']);
  });
});

it('누르는 사이 카드 바깥에 다른 손가락이 닿아도 이어서 센다', async () => {
  await sameGallery(() => {
    pointer('down', cardOf(1));
    pointer('down', '.foms-drawing-workshop__title');
    vi.advanceTimersByTime(500);
    expect(picked()).toEqual(ONE);
  });
});

it('마우스는 왼쪽 단추만 길게 누르기로 친다', async () => {
  await sameGallery(() => {
    pointer('down', cardOf(1), { pointerType: 'mouse', button: 2 });
    vi.advanceTimersByTime(500);
    expect(picked()).toEqual(NOTHING);
    pointer('down', cardOf(1), { pointerType: 'mouse', button: 0 });
    vi.advanceTimersByTime(500);
    expect(picked()).toEqual(ONE);
    pointer('down', cardOf(2), { pointerType: 'pen', button: 5 });
    vi.advanceTimersByTime(500);
    expect(picked().cards).toEqual(['1', '2']);
  });
});

it('길게 누른 뒤 누름이 따라오지 않았으면 다음 누름을 버리고, 새로 손을 대면 버리지 않는다', async () => {
  await sameGallery(() => {
    pointer('down', cardOf(1));
    vi.advanceTimersByTime(500);
    tap('.foms-drawing-workshop__title');
    tap(cardOf(2));
    expect(picked()).toEqual(ONE);
    tap(cardOf(2));
    expect(picked().cards).toEqual(['1', '2']);
    pointer('down', cardOf(1));
    vi.advanceTimersByTime(500);
    pointer('down', 'body');
    tap(cardOf(2));
    expect(picked()).toEqual(ONE);
  });
});

it('카드 바깥이나 다음 쪽 카드를 누르는 일은 건드리지 않는다', async () => {
  const more = '.foms-drawing-gallery-card--more';
  const { log } = await sameGallery(() => {
    longPress(cardOf(1));
    longPress(more);
    longPress('.foms-drawing-workshop__title');
    expect(picked()).toEqual(ONE);
  });
  expect(log).toEqual([expect.stringMatching(/^링크 \?/)]);
});

it('문서 자체에서 난 일에도 오류가 나지 않는다', async () => {
  const { log } = await sameGallery(() => {
    longPress(cardOf(1));
    ['pointerdown', 'click', 'change', 'contextmenu'].forEach((name) => { document.dispatchEvent(new Event(name)); });
    expect(picked()).toEqual({ ...ONE, boxes: [] });
  }, GALLERY_ONLY);
  expect(log).toEqual([]);
});

function menu(selector: string): boolean {
  const event = new MouseEvent('contextmenu', { bubbles: true, cancelable: true });
  document.querySelector(selector)!.dispatchEvent(event);
  return event.defaultPrevented;
}

it('태블릿에서는 카드 위의 브라우저 메뉴만 막는다', async () => {
  await sameGallery((_, tablet) => {
    expect([menu(cardOf(1)), menu('.foms-drawing-workshop__title')]).toEqual([true, false]);
    tablet.turn(false);
    expect(menu(cardOf(1))).toBe(false);
  });
});

it.each([['세로로 들었거나 PC 면', { isTablet: false }], ['태블릿 모양이 없으면', { styled: false }]])('%s 길게 눌러도 아무 일이 없다', async (_, tablet) => {
  const { log } = await sameGallery(() => {
    longPress(cardOf(1));
    expect(picked()).toEqual(NOTHING);
    expect(menu(cardOf(1))).toBe(false);
  }, { tablet });
  expect(log).toEqual([`링크 ${HOME}/1`]);
});

it('태블릿 모양이 늦게 실려도 그때부터 고르고, 한 번 본 뒤에는 다시 재지 않는다', async () => {
  await sameGallery(() => {
    longPress(cardOf(1));
    expect(picked()).toEqual(NOTHING);
    markStyled(true);
    longPress(cardOf(1));
    markStyled(false);
    touch(cardOf(2));
    expect(picked().cards).toEqual(['1', '2']);
    markStyled(true);
  }, { tablet: { styled: false } });
});

it.each([[' ready ', ['1']], ['wait', []]])('태블릿 모양의 표시가 "%s" 일 때 앞뒤 빈칸은 떼고 본다', async (mark, cards) => {
  await sameGallery(() => {
    vi.spyOn(window, 'getComputedStyle').mockReturnValue({ getPropertyValue: () => mark } as unknown as CSSStyleDeclaration);
    longPress(cardOf(1));
    expect(picked().cards).toEqual(cards);
  });
});

it.each(['addEventListener', 'addListener'] as const)('고르다가 태블릿을 세우면 고르기를 끈다(%s)', async (tells) => {
  await sameGallery((_, tablet) => {
    longPress(cardOf(1));
    tablet.turn(true);
    expect(picked()).toEqual(ONE);
    tablet.turn(false);
    expect(picked()).toEqual(NOTHING);
    tablet.turn(true);
    longPress(cardOf(2));
    expect(picked()).toEqual({ cards: ['2'], boxes: ['2'], bar: '1건 선택됨' });
  }, { tablet: { tells } });
});

it('누르는 사이 태블릿을 세워도 이미 센 길게 누르기는 고르기를 켠다', async () => {
  const { log } = await sameGallery((_, tablet) => {
    pointer('down', cardOf(1));
    tablet.turn(false);
    vi.advanceTimersByTime(500);
    expect(picked()).toEqual(ONE);
    tap(cardOf(1));
  });
  expect(log).toEqual([`링크 ${HOME}/1`]);
});
