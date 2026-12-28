/** 도면을 보며 고객컨펌을 적거나 돌려보내고 다음 도면으로 넘어가는 일. 요청과 글을 옛것과 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { cut, delayed, json, page } from '../support/server';
import { answered, Tab } from './dashboard-screen';
import { cardOf, tap } from './tablet-gallery-page';
import {
  act, BAR, chip, confirmUrl, filesText, imageOf, locked, note, press, returnUrl, reviewPage, runNewReview, sameReview, shown, thumb,
} from './tablet-review-page';

const HEAD = '{"Content-Type":"application/json"}';
const FINISHED = '알림 토스트 이 목록의 확정 대기 도면을 모두 검토했습니다 — 다음 페이지에서 계속하세요';
const RETRY = '전송 실패 — 다시 시도';
const STALE = '이미 처리된 도면입니다 — 목록을 새로고침하세요';
const confirmSent = (id: number): string => `${confirmUrl(id)} {} ${HEAD}`;
const returnSent = (id: number, text: string, sheet = 1): string => `${returnUrl(id)} {"note":"${text}","target_drawing_keys":["d${id}/${sheet}.png"]} ${HEAD}`;

const cardIds = (): (string | null)[] => Array.from(document.querySelectorAll('.foms-drawing-gallery-card[data-foms-drawing-status]'), (card) => card.getAttribute('data-order-id'));
const chips = (id: number): (string | null)[] => Array.from(document.querySelectorAll(`${cardOf(id)} .is-urgent`), (each) => each.textContent);

/** 까닭을 적고 돌려보낸다. */
async function sendBack(text: string): Promise<void> {
  await press(act('revise'));
  note().value = text;
  await press(act('send'));
}

describe('다음', () => {
  it('뒤의 확정 대기 카드로 넘어가고, 뒤에 없으면 앞에서 찾고, 하나도 없으면 창을 닫고 알린다', async () => {
    const { log } = await sameReview(async () => {
      await press(thumb(2));
      await press(act('skip'));
      expect(shown()).toMatchObject({ image: imageOf(5), counter: '이 목록 확정 대기 3 / 3' });
      await press(act('skip'));
      expect(shown()).toMatchObject({ image: imageOf(1), counter: '이 목록 확정 대기 1 / 3' });
      document.querySelectorAll(`${cardOf(2)},${cardOf(5)}`).forEach((card) => { card.remove(); });
      await press(act('skip'));
      expect(shown()).toBeNull();
    }, { ids: [1, 2, 3, 4, 5], cards: { 3: { status: 'RETURNED' }, 4: { files: null } } });
    expect(log).toEqual([FINISHED]);
  });

  it('확정 대기가 아닌 카드에서도 뒤의 카드로, 뒤에 없으면 맨 앞의 카드로 간다', async () => {
    await sameReview(async () => {
      await press(thumb(2));
      await press(act('skip'));
      expect(shown()?.image).toBe(imageOf(3));
      await press(thumb(4));
      await press(act('skip'));
      expect(shown()?.image).toBe(imageOf(1));
    }, { ids: [1, 2, 3, 4], cards: { 2: { status: 'CONFIRMED' }, 4: { status: 'CONFIRMED' } } });
  });

  it('다음 카드의 도면 글이 깨졌으면 보던 도면에 머문다', async () => {
    await sameReview(async () => {
      await press(thumb(1));
      await press(act('skip'));
      expect(shown()).toMatchObject({ image: imageOf(1), counter: '이 목록 확정 대기 1 / 3' });
    }, { cards: { 2: { files: '[' } } });
  });

  it('창이 멈추면 알리고 까닭을 남긴다', async () => {
    const { log } = await sameReview(async () => {
      await press(thumb(1));
      vi.spyOn(window.GlobalImageViewer!, 'open').mockImplementation(() => { throw new RangeError('멈춤'); });
      await press(act('skip'));
      expect(shown()?.status).toBe('처리 중 오류가 발생했습니다');
    });
    expect(log).toEqual(['알림 토스트 처리 중 오류가 발생했습니다', '오류 [foms-drawing-review] 1 RangeError']);
  });
});

describe('고객컨펌 완료', () => {
  it.each([['서버가 준 글', '다음 단계로 이동합니다.', '다음 단계로 이동합니다.'], ['글이 없으면 정해 둔 글', '', '고객컨펌 완료로 기록했습니다']])('카드를 빼고 다음 도면으로 간다. %s', async (_, message, told) => {
    const { log } = await sameReview(async (tab) => {
      tab.server.on(confirmUrl(1), () => json({ success: true, message }));
      await press(thumb(1));
      await press(act('confirm'));
      expect(cardIds()).toEqual(['2', '3']);
      expect(shown()).toMatchObject({ image: imageOf(2), counter: '이 목록 확정 대기 1 / 2', status: told });
      expect(locked()).toBe('0/9');
    });
    expect(log).toEqual([confirmSent(1), `알림 토스트 ${told}`]);
  });

  it('마지막 도면이면 창을 닫고, 다 봤다고 알린 다음 적었다고 알린다', async () => {
    const { log } = await sameReview(async (tab) => {
      tab.server.on(confirmUrl(1), () => json({ success: true, message: '됨' }));
      await press(thumb(1));
      await press(act('confirm'));
      expect([shown(), cardIds()]).toEqual([null, []]);
      expect(document.body.style.overflow).toBe('');
    }, { ids: [1] });
    expect(log).toEqual([confirmSent(1), FINISHED, '알림 토스트 됨']);
  });

  it.each([
    ['까닭이 있으면 그 글', json({ success: false, message: '전달된 도면에서만 됩니다.' }, 400), '전달된 도면에서만 됩니다.'],
    ['다른 사람이 먼저 바꿨으면 그 글', json({ success: false, code: 'STALE', message: '다른 사람이 먼저 바꿨습니다.' }, 409), '다른 사람이 먼저 바꿨습니다.'],
    ['까닭 없는 409', json({ success: false }, 409), RETRY], ['까닭 없는 403', json({ success: false, error: '이 칸은 읽지 않는다' }, 403), '권한이 없습니다'],
    ['까닭 없는 400', json({ success: false, message: '' }, 400), STALE], ['까닭 없는 500', json({}, 500), RETRY], ['빈 답', json(null), RETRY],
  ])('거절당하면 카드를 두고 막대에 적는다. %s', async (_, answer, told) => {
    const { log } = await sameReview(async (tab) => {
      tab.server.on(confirmUrl(1), () => answer);
      await press(thumb(1));
      await press(act('confirm'));
      expect(shown()).toMatchObject({ image: imageOf(1), status: told });
      expect([cardIds(), locked()]).toEqual([['1', '2', '3'], '0/9']);
    });
    expect(log).toEqual([confirmSent(1), `알림 토스트 ${told}`]);
  });

  it.each([['인터넷이 끊기면', cut, 'TypeError'], ['글자가 깨진 답이면', page(502), 'SyntaxError']])('%s 다시 하라고 알리고 단추를 풀어 준다', async (_, answer, name) => {
    const { log } = await sameReview(async (tab) => {
      tab.server.on(confirmUrl(1), () => answer);
      await press(thumb(1));
      await press(act('confirm'));
      expect([shown()?.status, cardIds(), locked()]).toEqual([RETRY, ['1', '2', '3'], '0/9']);
    });
    expect(log).toEqual([confirmSent(1), `알림 토스트 ${RETRY}`, `오류 [foms-drawing-review] 1 ${name}`]);
  });

  it('보내는 사이에는 단추가 모두 잠겨 두 번 눌러도 한 번만 보낸다', async () => {
    const { log } = await sameReview(async (tab) => {
      const slow = delayed();
      tab.server.on(confirmUrl(1), () => slow.reply);
      await press(thumb(1));
      tap(act('confirm'));
      expect(locked()).toBe('9/9');
      [act('confirm'), act('revise'), act('skip')].forEach(tap);
      expect(shown()?.buttons).toHaveLength(3);
      slow.send(json({ success: true }));
      await answered();
    });
    expect(log.filter((line) => line.startsWith('POST'))).toEqual([confirmSent(1)]);
  });

  it('토스트를 띄우는 스크립트가 없으면 막대에만 적는다', async () => {
    const { log } = await sameReview(async (tab) => {
      tab.server.on(confirmUrl(1), () => json({ success: false, message: '안 됨' }));
      await press(thumb(1));
      await press(act('confirm'));
      expect(shown()?.status).toBe('안 됨');
    }, { hasToast: false });
    expect(log).toEqual([confirmSent(1)]);
  });

  it('보낼 때 정해 둔 다음 카드로 간다', async () => {
    await sameReview(async (tab) => {
      const slow = delayed();
      tab.server.on(confirmUrl(1), () => slow.reply);
      await press(thumb(1));
      tap(act('confirm'));
      document.querySelector(cardOf(3))!.after(document.querySelector(cardOf(2))!);
      slow.send(json({ success: true }));
      await answered();
      expect(shown()).toMatchObject({ image: imageOf(2), counter: '이 목록 확정 대기 2 / 2' });
    });
  });
});

describe('수정 요청', () => {
  it.each([['서버가 준 글', '전송됐어요.', '전송됐어요.'], ['글이 없으면 정해 둔 글', undefined, '수정 요청 전송 완료']])('카드에 표시를 남기고 다음 도면으로 간다. %s', async (_, message, told) => {
    const { log } = await sameReview(async (tab) => {
      tab.server.on(returnUrl(1), () => json({ success: true, message }));
      await press(thumb(1));
      await sendBack('  손잡이 위치 \n');
      expect([chips(1), document.querySelector(cardOf(1))!.getAttribute('data-foms-drawing-status')]).toEqual([['수정 요청'], 'RETURNED']);
      expect(document.querySelector(`${cardOf(1)} .foms-drawing-gallery-card__top`)!.firstElementChild!.textContent).toBe('수정 요청');
      expect(shown()).toMatchObject({ image: imageOf(2), counter: '이 목록 확정 대기 1 / 2', status: told });
    });
    expect(log).toEqual([returnSent(1, '손잡이 위치'), `알림 토스트 ${told}`]);
  });

  it('이미 표시가 있거나 표시할 자리가 없는 카드에는 상태만 바꾼다', async () => {
    await sameReview(async (tab) => {
      [1, 2].forEach((id) => { tab.server.on(returnUrl(id), () => json({ success: true })); });
      document.querySelector(`${cardOf(1)} .is-order-change`)!.className = 'foms-drawing-gallery-chip is-urgent';
      document.querySelector(`${cardOf(2)} .foms-drawing-gallery-card__top`)!.remove();
      await press(thumb(1));
      await sendBack('문 폭');
      await sendBack('문 폭');
      expect([chips(1), chips(2)]).toEqual([['주문변경'], []]);
      expect(shown()?.image).toBe(imageOf(3));
    });
  });

  it('도면을 넘겨 보다가 돌려보내면 보고 있는 도면을 적는다', async () => {
    const { log } = await sameReview(async (tab) => {
      tab.server.on(returnUrl(1), () => json({ success: true, message: '됨' }));
      await press(thumb(1));
      await press('#global-viewer-next');
      expect(shown()?.image).toBe(imageOf(1, 2));
      await sendBack('치수');
    });
    expect(log[0]).toBe(returnSent(1, '치수', 2));
  });

  it('열쇠가 옛 이름으로 적힌 도면도 알아본다', async () => {
    const { log } = await sameReview(async (tab) => {
      tab.server.on(returnUrl(1), () => json({ success: true, message: '됨' }));
      await press(thumb(1));
      await sendBack('치수');
    }, { cards: { 1: { files: JSON.stringify([{ key: '', storage_key: 'd1/1.png', view_url: '/v/1.png' }]) } } });
    expect(log[0]).toBe(returnSent(1, '치수'));
  });

  it('까닭이 비었으면 적으라고 알리고 보내지 않는다', async () => {
    const { log } = await sameReview(async () => {
      await press(thumb(1));
      await sendBack(' \n ');
      expect([shown()?.status, locked()]).toEqual(['수정 요청 사유를 입력하세요', '0/9']);
    });
    expect(log).toEqual(['알림 토스트 수정 요청 사유를 입력하세요']);
  });

  it('도면의 열쇠를 모르면 다시 열라고 알리고 보내지 않는다', async () => {
    const { log } = await sameReview(async () => {
      await press(thumb(1));
      await sendBack('치수');
    }, { cards: { 1: { files: '[{"view_url":"/v/1.png"}]' } } });
    expect(log).toEqual(['알림 토스트 대상 도면을 확인할 수 없습니다 — 뷰어를 다시 열어 주세요']);
  });

  it('몇째 도면인지 모르는 창이면 첫 도면을 적고, 창이 도면보다 뒤를 가리키면 보내지 않는다', async () => {
    const { log } = await sameReview(async (tab) => {
      tab.server.on(returnUrl(1), () => json({ success: false, message: '안 됨' }));
      await press(thumb(1));
      const viewer = window.GlobalImageViewer as unknown as { getIndex?: () => number };
      viewer.getIndex = () => 9;
      await sendBack('치수');
      delete viewer.getIndex;
      await press(act('send'));
    }, { cards: { 1: { files: filesText(1, 3) } } });
    expect(log).toEqual(['알림 토스트 대상 도면을 확인할 수 없습니다 — 뷰어를 다시 열어 주세요', returnSent(1, '치수'), '알림 토스트 안 됨']);
  });

  it.each([
    ['거절당하면', json({ success: false, message: '전달 상태에서만 됩니다.' }, 400), '전달 상태에서만 됩니다.', []],
    ['끊기면', cut, RETRY, ['오류 [foms-drawing-review] 1 TypeError']],
  ])('%s 적던 글과 칸을 그대로 두고 까닭을 적는다', async (_, answer, told, more) => {
    const { log } = await sameReview(async (tab) => {
      tab.server.on(returnUrl(1), () => answer);
      await press(thumb(1));
      await press(act('revise'));
      await press(chip('마감/색상 확인'));
      await press(act('send'));
      expect([note().value, shown()?.buttons.length, shown()?.status, chips(1)]).toEqual(['마감/색상 확인', 6, told, []]);
      expect([document.querySelector(cardOf(1))!.getAttribute('data-foms-drawing-status'), locked()]).toEqual(['TRANSFERRED', '0/9']);
    });
    expect(log).toEqual([returnSent(1, '마감/색상 확인'), `알림 토스트 ${told}`, ...more]);
  });

  it('보내기를 두 번 눌러도 한 번만 보내고, 마지막 도면이면 창을 닫는다', async () => {
    const { log } = await sameReview(async (tab) => {
      const slow = delayed();
      tab.server.on(returnUrl(1), () => slow.reply);
      await press(thumb(1));
      await press(act('revise'));
      note().value = '치수';
      tap(act('send'));
      tap(act('send'));
      expect(locked()).toBe('9/9');
      slow.send(json({ success: true, message: '됨' }));
      await answered();
      expect(shown()).toBeNull();
    }, { ids: [1] });
    expect(log).toEqual([returnSent(1, '치수'), FINISHED, '알림 토스트 됨']);
  });
});

describe('보내는 사이 창을 닫으면', () => {
  it('닫은 채로 두었을 때 다음 도면이 저절로 뜬다', async () => {
    await sameReview(async (tab) => {
      const slow = delayed();
      tab.server.on(confirmUrl(1), () => slow.reply);
      await press(thumb(1));
      tap(act('confirm'));
      await press('#global-viewer-close');
      expect([shown(), document.querySelector(BAR)]).toEqual([null, null]);
      slow.send(json({ success: true, message: '됨' }));
      await answered();
      expect(shown()).toMatchObject({ image: imageOf(2), status: '됨' });
    });
  });

  it('다른 도면을 열었을 때 안 된 까닭은 새 막대에 적힌다', async () => {
    await sameReview(async (tab) => {
      const slow = delayed();
      tab.server.on(confirmUrl(1), () => slow.reply);
      await press(thumb(1));
      tap(act('confirm'));
      await press('#global-viewer-close');
      await press(thumb(3));
      expect(locked()).toBe('0/9');
      slow.send(json({ success: false, message: '안 됨' }));
      await answered();
      expect(shown()).toMatchObject({ image: imageOf(3), status: '안 됨' });
    });
  });

  it('관리 시트의 그림을 띄웠으면 토스트로만 알린다', async () => {
    const { log } = await sameReview(async (tab) => {
      const slow = delayed();
      tab.server.on(confirmUrl(1), () => slow.reply);
      await press(thumb(1));
      const strip = document.querySelector(thumb(2))!;
      strip.removeAttribute('data-foms-drawing-files');
      strip.setAttribute('data-view-url', '/v/9.png');
      tap(act('confirm'));
      await press(thumb(2));
      slow.send(json({ success: false, message: '안 됨' }));
      await answered();
      expect(shown()).toMatchObject({ image: '/v/9.png', status: null });
    });
    expect(log).toEqual([confirmSent(1), '알림 토스트 안 됨']);
  });
});

it('까닭이 묶음으로 오면 새것은 그 안의 글을 보이고, 글이 없으면 상태에 맞는 글을 보인다', async () => {
  await sameReview(() => undefined);
  const tab = new Tab(runNewReview, reviewPage());
  await tab.enterList();
  tab.server.on(confirmUrl(1), () => json({ success: false, message: { code: 'NO', message: '권한이 없습니다.' } }, 403));
  await press(thumb(1));
  await press(act('confirm'));
  expect(shown()?.status).toBe('권한이 없습니다.');
  tab.server.on(confirmUrl(1), () => json({ success: false, message: { code: 'NO' } }, 400));
  await press(act('confirm'));
  expect(shown()?.status).toBe(STALE);
});
