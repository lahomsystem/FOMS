/** 재시공 카드의 [도면 그대로 공장으로] · [이 장 도면 고치기]. 옛 스크립트와 새 엔트리를 같은 카드에서 눌러 견준다. */
import { describe, expect, it, vi } from 'vitest';
import { need, textOf } from '../support/screen';
import { cut, delayed, json, page } from '../support/server';
import { BUNDLE } from './card-screen';
import { calm } from './document';
import { type CardScreen, piece, sameCards } from './transfer-screen';

const REMAKE = 'drawing/workbench-remake';
const FACTORY = '[data-rmk-route="factory"]';
const FIX = '[data-rmk-route="fix"]';
const LINE = '[data-rmk-msg]';
const FAIL = '저장하지 못했어요. 잠시 뒤 다시 해 주세요.';

/** 템플릿의 재시공 카드. 아직 정하지 않아 단추 둘이 있다. */
function card(orderId = '7/가', reason = 'measure'): string {
  const holder = piece('workbench_remake_card', '<section', '<script');
  const made = need(holder, '#rmk-card');
  made.setAttribute('data-order-id', orderId);
  made.setAttribute('data-fix-reason', reason);
  made.setAttribute('data-wizard-url', `/wizard/${orderId}`);
  need(holder, FACTORY).innerHTML = '<i>도면 그대로 공장으로</i>';
  return holder.innerHTML;
}

const remake = <T>(scene: (screen: CardScreen) => Promise<T>, html = card()): Promise<T> => sameCards(async (screen) => {
  document.body.innerHTML = html;
  await screen.run(REMAKE);
  return scene(screen);
});

const areDisabled = (): boolean[] => [FACTORY, FIX].map((selector) => need<HTMLButtonElement>(document, selector).disabled);
const bodyOf = ([, options]: unknown[]): unknown => JSON.parse((options as { body: string }).body);
const moves = (screen: CardScreen): unknown[] => (screen.log as unknown[][]).filter(([what]) => what === '새로 읽는다' || what === '옮긴다');

describe('정하기', () => {
  it('공장으로 보내면 제작 잘못으로 저장하고 새로 읽는다', async () => {
    await remake(async (screen) => {
      screen.replies.push(json({ success: true, data: {} }));
      await screen.press(`${FACTORY} i`);
      expect(screen.sent()).toEqual([['/api/orders/7%2F%EA%B0%80/remake/decide', {
        method: 'POST',
        credentials: 'same-origin',
        headers: { 'Content-Type': 'application/json', Accept: 'application/json', 'Idempotency-Key': '열쇠-1' },
        body: '{"route":"factory","decided_reason":"make"}',
      }]]);
      expect([moves(screen), areDisabled()]).toEqual([[['새로 읽는다']], [true, true]]);
    });
  });

  it.each([['카드에 실린 까닭', 'measure', 'measure'], ['까닭이 비었음', '', 'drawing']])('고치기로 하면 저장하고 마법사를 연다: %s', async (_, reason, sent) => {
    await remake(async (screen) => {
      screen.replies.push(json({ success: true }));
      await screen.press(FIX);
      expect(screen.sent().map(bodyOf)).toEqual([{ route: 'fix', decided_reason: sent }]);
      expect([moves(screen), areDisabled()]).toEqual([[['옮긴다', '/wizard/7/가']], [true, true]]);
    }, card('7/가', reason));
  });

  it('모르는 단추는 적힌 그대로 보내 서버가 가리게 한다', async () => {
    await remake(async (screen) => {
      need(document, FIX).setAttribute('data-rmk-route', '모름');
      await screen.press('[data-rmk-route="모름"]');
      expect(screen.sent().map(bodyOf)).toEqual([{ route: '모름', decided_reason: 'measure' }]);
    });
  });

  it.each([
    ['까닭이 글', json({ success: false, error: '이미 정했어요', message: '안 씀' }, 409), '이미 정했어요'],
    ['까닭이 묶음', json({ success: false, error: BUNDLE }, 500), BUNDLE.message],
    ['까닭이 다른 칸에만', json({ success: false, message: '막혔어요' }, 400), '막혔어요'],
    ['까닭이 없음', json({ success: false }, 400), FAIL],
    ['빈 답', json(null), FAIL],
    ['인터넷 끊김', () => cut(), '인터넷 연결을 확인해 주세요.'],
    ['JSON 이 아님', page(502), FAIL],
  ])('저장하지 못하면 단추 옆에 까닭을 적고 다시 누를 수 있다: %s', async (_, answer, text) => {
    await remake(async (screen) => {
      screen.replies.push(answer, json({ success: true }));
      await screen.press(FIX);
      expect([textOf(document, LINE), need(document, LINE).className, areDisabled(), moves(screen)]).toEqual([text, 'rmk-hint is-error', [false, false], []]);
      await screen.press(FACTORY);
      expect((screen.sent()[1]?.[1] as { headers: Record<string, string> }).headers['Idempotency-Key']).toBe('열쇠-2');
      expect(moves(screen)).toEqual([['새로 읽는다']]);
    });
  });

  it('까닭을 적을 자리가 없어도 다시 누를 수 있다', async () => {
    await remake(async (screen) => {
      need(document, LINE).remove();
      screen.replies.push(json({ success: false }));
      await screen.press(FIX);
      expect(areDisabled()).toEqual([false, false]);
    });
  });

  it('randomUUID 가 없으면 시각과 난수로 열쇠를 만든다', async () => {
    await remake(async (screen) => {
      vi.spyOn(Date, 'now').mockReturnValue(1234);
      vi.spyOn(Math, 'random').mockReturnValue(0.5);
      vi.stubGlobal('crypto', {});
      await screen.press(FIX);
      expect((screen.sent()[0]?.[1] as { headers: Record<string, string> }).headers['Idempotency-Key']).toBe('rmk-1234-8');
    });
  });

  it('카드 밖의 같은 단추는 건드리지 않는다', async () => {
    await remake(async (screen) => {
      document.body.insertAdjacentHTML('beforeend', '<button data-rmk-route="factory" id="outside"></button>');
      await screen.press('#outside');
      await screen.press('.rmk-title');
      expect([screen.sent(), areDisabled()]).toEqual([[], [false, false]]);
    });
  });
});

describe('저장하는 사이', () => {
  it('다른 단추를 눌러도 한 번만 보낸다', async () => {
    await remake(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.press(FACTORY);
      expect(areDisabled()).toEqual([true, true]);
      await screen.press(FIX);
      late.send(json({ success: true }));
      await calm();
      expect([screen.sent().length, moves(screen)]).toEqual([1, [['새로 읽는다']]]);
    });
  });

  it.each([
    ['되면 누른 카드의 마법사를 연다', { success: true }, [['옮긴다', '/wizard/7/가']]],
    ['안 되면 새 카드를 그대로 둔다', { success: false, error: '바빠요' }, []],
  ])('다른 화면에 갔다 와도 끝나기 전에는 듣지 않는다. %s', async (_, answer, expected) => {
    await remake(async (screen) => {
      const late = delayed();
      screen.replies.push(late.reply);
      await screen.press(FIX);
      document.body.innerHTML = card('8');
      const before = textOf(document, LINE);
      await screen.run(REMAKE);
      await screen.press(FACTORY);
      expect(screen.sent()).toHaveLength(1);
      late.send(json(answer));
      await calm();
      expect([moves(screen), textOf(document, LINE)]).toEqual([expected, before]);
      await screen.press(FACTORY);
      expect(screen.sent()[1]?.[0]).toBe('/api/orders/8/remake/decide');
    });
  });
});

it.each([['옛', '새'], ['새', '옛'], ['새', '새']] as const)('화면을 갈아 끼워도 한 번만 보낸다: %s → %s', async (...sides) => {
  await sameCards(async (screen) => {
    for (const side of sides) {
      document.body.innerHTML = card();
      await screen.load(side, REMAKE);
    }
    screen.replies.push(json({ success: true }));
    await screen.press(FACTORY);
    expect(screen.sent()).toHaveLength(1);
  });
});
