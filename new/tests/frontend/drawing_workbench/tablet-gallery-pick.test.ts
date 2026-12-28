/** 고른 카드를 막대에 세고 일괄 배정 창에 넘기는 일. */
import { expect, it, vi } from 'vitest';
import { json } from '../support/server';
import { answered } from './dashboard-screen';
import { BAR, BAR_ASSIGN, BAR_CLEAR, BULK, cardOf, GALLERY_ONLY, longPress, picked, sameGallery, tap, touch } from './tablet-gallery-page';

const USERS = 'GET /erp/api/users?team=DRAWING {}';
const NOTHING = { cards: [], boxes: [], bar: null };
const HEAD = '{"Content-Type":"application/json"}';

function setBox(id: number, checked: boolean): void {
  document.querySelector<HTMLInputElement>(`.order-checkbox[value="${id}"]`)!.checked = checked;
}

/** PC 목록의 묶음 막대가 센 수. 고르기 칸이 바뀌었다고 알려야 따라온다. */
const countOnPc = (): string => document.getElementById('selected-count')!.textContent;

it('막대는 고르기를 처음 켤 때 문서 끝에 하나만 붙인다', async () => {
  await sameGallery(() => {
    expect(document.querySelector(BAR)).toBeNull();
    longPress(cardOf(1));
    tap(BAR_CLEAR);
    longPress(cardOf(2));
    expect(document.querySelectorAll(`body > ${BAR}`)).toHaveLength(1);
    expect(document.querySelector(BAR)!.outerHTML).toMatchInlineSnapshot(`"<div class="foms-tablet-bulk-bar" role="toolbar" aria-label="도면 선택 작업"><span class="foms-tablet-bulk-bar__count"><strong>1</strong>건 선택됨</span><button type="button" class="foms-tablet-bulk-bar__action" data-foms-drawing-select-assign="">일괄 배정</button><button type="button" class="foms-tablet-bulk-bar__clear" data-foms-drawing-select-clear="">선택 해제</button></div>"`);
  });
});

it('고르기를 켜면 카드 모음에 표시하고, 끄면 모두 되돌린다', async () => {
  const cards = (): string => document.querySelector('.foms-drawing-gallery')!.className;
  await sameGallery(() => {
    longPress(cardOf(1));
    touch(cardOf(2));
    expect([cards(), countOnPc()]).toEqual(['foms-drawing-gallery is-size-md is-selecting', '2']);
    expect(document.querySelector(cardOf(1))!.getAttribute('aria-pressed')).toBe('true');
    tap(BAR_CLEAR);
    expect([cards(), picked()]).toEqual(['foms-drawing-gallery is-size-md', NOTHING]);
    expect(document.querySelector(cardOf(1))!.getAttribute('aria-pressed')).toBe('false');
    expect(document.getElementById('batch-action-bar')!.classList.contains('d-none')).toBe(true);
  });
});

it('일괄 배정을 누르면 고른 주문으로 담당 창을 열고, 저장도 그 주문에만 한 번 한다', async () => {
  const { log } = await sameGallery(async (tab) => {
    tab.server.on('POST /api/orders/batch-assign-draftsman', () => json({ success: true, message: '됨' }));
    longPress(cardOf(3));
    touch(cardOf(1));
    tap(BAR_ASSIGN);
    await answered();
    tab.check('input[name="batch_draftsman_user"][value="11"]');
    await tab.press('#btn-save-batch-assign');
  });
  expect(log).toEqual([
    '창 열림 batchAssignModal', USERS, '물음 선택한 2건의 주문에 담당자를 일괄 지정하시겠습니까?',
    `POST /api/orders/batch-assign-draftsman {"order_ids":[1,3],"user_ids":[11]} ${HEAD}`, '알림 됨', '창 닫힘 batchAssignModal', '새로 읽음',
  ]);
});

it('고른 것이 없으면 창을 열지 않고 알린다', async () => {
  const { log } = await sameGallery(() => {
    longPress(cardOf(1));
    touch(cardOf(1));
    tap(BAR_ASSIGN);
  });
  expect(log).toEqual(['알림 카드를 눌러 주문을 선택하세요.']);
});

it('PC 목록의 고르기 칸이 어긋나 있으면 창을 열기 전에 고른 카드대로 맞춘다', async () => {
  await sameGallery(async () => {
    longPress(cardOf(1));
    setBox(1, false);
    setBox(2, true);
    tap(BAR_ASSIGN);
    expect([picked().boxes, countOnPc()]).toEqual([['1'], '1']);
    await answered();
  });
});

it('이미 고른 카드를 다시 길게 눌러도 어긋난 고르기 칸은 건드리지 않는다', async () => {
  await sameGallery(() => {
    longPress(cardOf(1));
    setBox(1, false);
    longPress(cardOf(1));
    expect(picked()).toEqual({ cards: ['1'], boxes: [], bar: '1건 선택됨' });
  });
});

it('고르기를 껐다가 단추로 다시 켜면 0건부터 센다', async () => {
  await sameGallery(() => {
    longPress(cardOf(1));
    tap(BAR_CLEAR);
    tap(BULK);
    expect(picked()).toEqual({ ...NOTHING, bar: '0건 선택됨' });
  });
});

it('고르기를 끄면 PC 목록에서 따로 켜 둔 칸도 끈다', async () => {
  await sameGallery((tab) => {
    tab.check('.order-checkbox[value="3"]');
    longPress(cardOf(1));
    expect(picked()).toEqual({ cards: ['1'], boxes: ['1', '3'], bar: '1건 선택됨' });
    tap(BAR_CLEAR);
    expect(picked()).toEqual(NOTHING);
  });
});

it('고르기 칸이 이미 카드와 같으면 바뀌었다고 알리지 않는다', async () => {
  const { log } = await sameGallery((tab) => {
    document.addEventListener('change', (event) => { tab.log.push(`바뀜 ${(event.target as HTMLInputElement).value}`); });
    setBox(1, true);
    longPress(cardOf(1));
    touch(cardOf(2));
    tap(BULK);
    tap(BAR_CLEAR);
  });
  expect(log).toEqual(['바뀜 2', '창 열림 batchAssignModal', USERS, '바뀜 1', '바뀜 2']);
});

it('일괄 배정 단추는 고르기를 켜고, 고른 것이 없으면 끄고, 있으면 창을 연다', async () => {
  const { log } = await sameGallery((tab) => {
    tap(`${BULK} i`);
    expect(picked()).toEqual({ ...NOTHING, bar: '0건 선택됨' });
    tap(BULK);
    expect(picked()).toEqual(NOTHING);
    tap(BULK);
    touch(cardOf(2));
    tab.log.push('고름');
    tap(BULK);
    expect(picked()).toEqual({ cards: ['2'], boxes: ['2'], bar: '1건 선택됨' });
  });
  expect(log).toEqual(['고름', '창 열림 batchAssignModal', USERS]);
});

it('일괄 배정 단추는 태블릿이 아니어도 고르기를 켜지만, 카드는 여느 때처럼 열린다', async () => {
  const { log } = await sameGallery(() => {
    tap(BULK);
    tap(cardOf(1));
    expect(picked()).toEqual({ ...NOTHING, bar: '0건 선택됨' });
  }, { tablet: { isTablet: false } });
  expect(log).toEqual(['링크 /erp/drawing-workbench/1']);
});

it('담당 창을 여는 스크립트가 없으면 새로고침하라고 알리고, 나중에 실리면 연다', async () => {
  const names = window as unknown as Record<string, unknown>;
  const { log } = await sameGallery((tab) => {
    longPress(cardOf(1));
    tap(BAR_ASSIGN);
    names.openBatchAssignModal = '함수가 아님';
    tap(BAR_ASSIGN);
    names.openBatchAssignModal = () => { tab.log.push('담당 창'); };
    tap(BAR_ASSIGN);
  }, GALLERY_ONLY);
  const missing = '알림 일괄 배정을 사용할 수 없습니다. 페이지를 새로고침해 주세요.';
  expect(log).toEqual([missing, missing, '담당 창']);
});

it('PC 목록에 없는 주문의 카드도 골라 세고, 번호가 빈 카드는 고르지 않는다', async () => {
  await sameGallery(() => {
    longPress(cardOf(1));
    document.querySelector(cardOf(2))!.setAttribute('data-order-id', '');
    touch('.foms-drawing-gallery-card[data-order-id=""]');
    expect(picked()).toEqual({ cards: ['1'], boxes: [], bar: '1건 선택됨' });
  }, GALLERY_ONLY);
});

it('카드 모음이 사라진 사이에도 고르기를 켜고 끌 수 있다', async () => {
  const { log } = await sameGallery(() => {
    tap(BULK);
    tap(BULK);
    expect(picked()).toEqual(NOTHING);
    vi.advanceTimersByTime(1000);
  }, { ...GALLERY_ONLY, page: () => '<button data-foms-drawing-bulk-assign>일괄 배정</button>' });
  expect(log).toEqual([]);
});
