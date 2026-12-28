/** 확정 도면 펜 화면. 옛 스크립트와 새 엔트리를 같은 화면에서 눌러 남은 HTML · 보낸 요청 · 안내 글을 견준다. */

import { describe, expect, it, vi } from 'vitest';
import { calm, hung } from './document';
import { line, only, reply, samePen, savedReply, sheet, sheetsReply, URL_7, type PenPage } from './pen-screen';

const LIST = `GET ${URL_7}`;
const SAVE = `PUT ${URL_7}`;
const PEN = (name: string): string => `[data-pp-pen="${name}"]`;
const SHEET = (index: number): string => `[data-dw-fp-sheet="${index}"]`;
const LOAD_FAIL = '도면을 받지 못했어요. 잠시 뒤 다시 눌러 주세요.';

const toast = (page: PenPage): string => {
  const box = page.el('[data-pp-ptoast]');
  return box.hidden ? '' : box.textContent ?? '';
};
const note = (page: PenPage, what: unknown): void => { page.log.push(['본다', what]); };

async function openWith(page: PenPage, ...sheets: object[]): Promise<void> {
  page.on(LIST, () => sheetsReply(...sheets));
  await page.open();
  page.look('연 모습');
}

describe('펜 화면 열기', () => {
  it('생산 펜을 차례대로 한 번만 받고, 아직 저장하지 않은 첫 장을 연다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1, { saved: true }), sheet(2, { is_image: false }), sheet(3));
      note(page, page.el(SHEET(2)).getAttribute('aria-pressed'));
      await page.press(PEN('cancel'));
      await page.open();
    });
    expect(only(log, '받는다')).toEqual(['/css-parts.css', '/css-pen.css', ...['live', 'erase', 'white', 'ink', 'touch', 'mag', 'mag-fwd', 'native'].map((name) => `/js-${name}.js`)]);
    expect(only(log, '본다')).toEqual(['true']);
    expect(only(log, '보낸다')).toHaveLength(2);
  });

  it.each([
    ['연결이 끊김', () => { throw new TypeError('Failed to fetch'); }],
    ['JSON 이 아닌 답', () => new Response('<html>', { status: 502 })],
    ['거절', () => reply({ success: false, data: { sheets: [sheet(1)] } }, 403)],
    ['빈 답', () => reply(null)],
    ['도면이 없음', () => sheetsReply()],
    ['목록이 아님', () => reply({ success: true, data: { sheets: 'x' } })],
  ])('목록을 받지 못하면 알리고 다시 누를 수 있다: %s', async (_, answer) => {
    const log = await samePen(async (page) => {
      page.on(LIST, answer);
      await page.open();
      page.look('못 연 모습');
      await openWith(page, sheet(1));
    });
    expect(only(log, '알림 창')).toEqual([LOAD_FAIL]);
  });

  it.each(['js-live', 'js-ink', 'js-native'])('생산 펜 %s 를 받지 못하면 알리고 단추를 되살린다', async (name) => {
    const log = await samePen(async (page) => {
      page.broken.add(name);
      page.on(LIST, () => sheetsReply(sheet(1)));
      await page.open();
      page.look('못 연 모습');
      page.broken.clear();
      await page.open();
    });
    expect(only(log, '알림 창')[0]).toBe(LOAD_FAIL);
  });

  it('받는 동안 또 눌러도 한 번만 열고, 열린 뒤에는 다시 열지 않는다', async () => {
    const log = await samePen(async (page) => {
      page.on(LIST, () => sheetsReply(sheet(1)));
      page.el('[data-handover-pen] i').click();
      note(page, (page.el('[data-handover-pen]') as HTMLButtonElement).disabled);
      page.el('[data-handover-pen] i').click();
      await calm();
      await page.open();
    });
    expect(only(log, '본다')).toEqual([true]);
    expect(only(log, '보낸다')).toHaveLength(1);
    expect(only(log, '판을 만든다')).toHaveLength(1);
  });

  it('펜 화면이 없는 주문의 단추는 아무 일도 하지 않는다', async () => {
    const log = await samePen(async (page) => {
      page.el('[data-dw-final-pen]').setAttribute('data-order-id', '8');
      await page.open();
      page.look('그대로');
    });
    expect(only(log, '보낸다')).toEqual([]);
  });

  it('PDF 장은 쓰지 못하게 두고 까닭을 띄운 채로 둔다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1, { is_image: false }));
      vi.advanceTimersByTime(10_000);
      note(page, [toast(page), (page.el(PEN('save')) as HTMLButtonElement).disabled]);
    });
    expect(only(log, '본다')).toEqual([['그림 도면만 펜으로 저장할 수 있어요. PDF 는 파일로 올려 주세요.', true]]);
    expect(only(log, '쓰게 한다')).toEqual([false]);
  });
});

describe('전에 저장한 장을 다시 열기', () => {
  const NOTE = `${LIST}?key=k1%2Fa`;
  const before = { objects: [line(1)], base_w: 1400, base_h: 990 };
  const saved = sheet(1, { key: 'k1/a', pen: true, saved: true, base_url: '/files/first.png' });

  it('처음 그림 위에 전에 쓴 것을 얹고, 그 장을 다시 열 때는 또 받지 않는다', async () => {
    const log = await samePen(async (page) => {
      page.on(NOTE, () => savedReply({ note: before }));
      await openWith(page, saved);
      note(page, page.el('[data-pp-v-img]').getAttribute('src'));
      await page.press(PEN('cancel'));
      page.look('손대지 않아 바로 닫힘');
      await page.open();
    });
    expect(only(log, '본다')).toEqual(['/files/first.png']);
    expect(only(log, '얹는다')[0]).toEqual([[line(1)], before]);
  });

  it('두 장을 오가도 기록은 한 번만 받고, 다 지운 것도 고친 것으로 들고 있는다', async () => {
    const log = await samePen(async (page) => {
      page.on(NOTE, () => savedReply({ note: before }));
      await openWith(page, saved, sheet(2, { saved: true }));
      await page.press(SHEET(1));
      await page.press(SHEET(0));
      page.ink().strokes = [];
      page.ink().isDirty = true;
      await page.press(SHEET(1));
      await page.press(SHEET(0));
      await page.press(PEN('cancel'));
      page.look('버릴지 묻는다');
    });
    expect(only(log, '얹는다').map((args) => (args as unknown[])[0])).toEqual([[line(1)], [], [line(1)], [], []]);
    expect(only(log, '보낸다')).toHaveLength(2);
  });

  it.each([
    ['연결이 끊김', () => { throw new TypeError('Failed to fetch'); }],
    ['거절', () => reply({ success: false }, 404)],
    ['기록이 아님', () => savedReply({ note: { objects: 'x' } })],
    ['JSON 이 아닌 답', () => new Response('<html>')],
  ])('기록을 받지 못하면 쓰지도 저장하지도 못하게 둔다: %s', async (_, answer) => {
    const log = await samePen(async (page) => {
      page.on(NOTE, answer);
      await openWith(page, saved);
      note(page, toast(page));
      page.el(PEN('save')).removeAttribute('disabled');
      await page.press(PEN('save'));
    });
    expect(only(log, '본다')).toEqual(['전에 쓴 기록을 불러오지 못했어요. 잠시 뒤 다시 열어 주세요.']);
    expect(only(log, '얹는다')).toEqual([]);
    expect(only(log, '보낸다')).toHaveLength(2);
  });

  it('기록을 받는 사이 다른 장으로 갔으면 늦게 온 기록을 얹지 않는다', async () => {
    const log = await samePen(async (page) => {
      let send = (): void => undefined;
      page.on(NOTE, () => new Promise((resolve) => { send = () => resolve(savedReply({ note: before })); }));
      await openWith(page, saved, sheet(2, { saved: true }));
      await page.press(SHEET(1));
      page.ink().write(line(5));
      send();
      await calm();
      await page.press(PEN('cancel'));
      page.look('묻는 줄');
    });
    expect(only(log, '얹는다')).toEqual([[[], { objects: [] }]]);
  });

  it('판이 기록을 얹지 못한 장은 쓰게 하지 않는다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1), sheet(2));
      page.failNextMount();
      await page.press(SHEET(1));
      note(page, (page.el(PEN('save')) as HTMLButtonElement).disabled);
    });
    expect(only(log, '본다')).toEqual([true]);
    expect(only(log, '쓰게 한다')).toEqual([true]);
  });

  it('얹는 사이 다른 장으로 갔으면 떠난 장을 쓰게 하지 않는다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1), sheet(2));
      let finish = (): void => undefined;
      page.el(SHEET(1)).click();
      page.ink().mounted = () => new Promise((resolve) => { finish = () => resolve(true); });
      await calm();
      await page.press(SHEET(0));
      finish();
      await calm();
    });
    expect(only(log, '얹는다')).toHaveLength(3);
    expect(only(log, '쓰게 한다')).toEqual([true, true]);
  });

  it('펜으로 고쳐 저장해도 바탕은 처음 그림 그대로다', async () => {
    const log = await samePen(async (page) => {
      page.on(NOTE, () => savedReply({ note: before }));
      await openWith(page, saved, sheet(2));
      await page.press(SHEET(0));
      page.on(SAVE, () => savedReply({ current_key: 'new/1' }));
      await page.press(PEN('save'));
      await page.press(SHEET(0));
      note(page, page.el('[data-pp-v-img]').getAttribute('src'));
    });
    expect(only(log, '본다')).toEqual(['/files/first.png']);
  });

  it('얹는 사이 닫았으면 쓰게 하지 않는다', async () => {
    const log = await samePen(async (page) => {
      let send = (): void => undefined;
      page.on(NOTE, () => new Promise((resolve) => { send = () => resolve(savedReply({ note: before })); }));
      await openWith(page, saved);
      await page.press(PEN('cancel'));
      send();
      await calm();
    });
    expect(only(log, '쓰게 한다')).toEqual([]);
  });
});

describe('머리 줄', () => {
  it('도구 · 색 · 지우개 · 화이트 · 굵기를 고르고 단추에 보인다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      for (const choice of ['[data-pp-tool="marker"]', '[data-pp-color="#22e06b"]', '[data-pp-tool="erase"]', '[data-pp-eraser="large"]', '[data-pp-tool="white"]', '[data-pp-wmode="rect"]', '[data-pp-tool="pen"]']) {
        await page.press(choice);
        page.look(choice);
        note(page, toast(page));
      }
      const range = page.el('[data-pp-width-range]') as HTMLInputElement;
      range.value = '7.5';
      range.dispatchEvent(new Event('input', { bubbles: true }));
      page.el('[data-pp-ptext]').dispatchEvent(new Event('input', { bubbles: true }));
      page.look('굵기');
    });
    expect(only(log, '고른다')).toEqual([['tool', 'marker'], ['color', '#22e06b'], ['tool', 'erase'], ['eraser', 'large'], ['tool', 'white'], ['wmode', 'rect'], ['tool', 'pen'], ['width', 7.5]]);
    expect(only(log, '본다')[2]).toBe('닿은 선이나 글은 통째로 지워져요. 크기는 옆에서 고를 수 있어요.');
  });

  it('되돌리기와 다시 하기는 할 것이 있을 때만 켜지고, 안내 글은 3.2초 뒤에 사라진다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      const looks = (): void => note(page, ['undo', 'redo'].map((name) => (page.el(PEN(name)) as HTMLButtonElement).disabled));
      looks();
      page.ink().write(line(1));
      looks();
      await page.press(PEN('undo'));
      looks();
      await page.press(PEN('redo'));
      await page.press('[data-pp-tool="erase"]');
      vi.advanceTimersByTime(3199);
      note(page, toast(page) !== '');
      vi.advanceTimersByTime(1);
      note(page, toast(page));
    });
    expect(only(log, '본다')).toEqual([[true, true], [false, true], [true, false], true, '']);
  });

  it('앞에 띄운 글의 시간이 다 되어도, 뒤에 띄운 머무는 글은 사라지지 않는다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      await page.press('[data-pp-tool="erase"]');
      page.ink().options.onLimit();
      vi.advanceTimersByTime(5000);
      note(page, toast(page));
    });
    expect(only(log, '본다')).toEqual(['기록이 너무 많아요. 조금 지우고 다시 저장해 주세요.']);
  });

  it('닫았다가 다시 열어도 글 칸을 떠날 때 한 번만 얹는다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      await page.press(PEN('cancel'));
      await page.open();
      const count = only(page.log, '글을 얹는다').length;
      page.el('[data-pp-ptext]').dispatchEvent(new Event('blur'));
      note(page, only(page.log, '글을 얹는다').length - count);
    });
    expect(only(log, '본다')).toEqual([1]);
  });

  it('그림 위의 글 칸은 Enter 로 얹고 Esc 로 버리며, Esc 로 펜 화면이 닫히지 않는다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      const text = page.el('[data-pp-ptext]');
      for (const key of ['a', 'Enter', 'Escape']) {
        const event = new KeyboardEvent('keydown', { key, bubbles: true, cancelable: true });
        text.dispatchEvent(event);
        note(page, [key, event.defaultPrevented]);
      }
      text.dispatchEvent(new Event('blur'));
      page.look('그대로 열림');
      window.dispatchEvent(new Event('resize'));
      page.ink().options.onLimit();
      note(page, toast(page));
      document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      page.look('바깥에서 Esc 를 누르면 닫힘');
      text.dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }));
      text.dispatchEvent(new Event('blur'));
      window.dispatchEvent(new Event('resize'));
    });
    expect(only(log, '본다')).toEqual([['a', false], ['Enter', true], ['Escape', true], '기록이 너무 많아요. 조금 지우고 다시 저장해 주세요.']);
    expect(only(log, '판 크기를 맞춘다')).toHaveLength(1);
  });

  it('쓴 것이 있으면 버릴지 묻고, 계속 쓰거나 버린다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1), sheet(2));
      page.ink().write(line(1));
      await page.press(SHEET(1));
      await page.press(PEN('cancel'));
      page.look('묻는다');
      await page.press(PEN('keep'));
      page.look('계속 쓴다');
      await page.press(SHEET(0));
      await page.press(PEN('cancel'));
      await page.press(PEN('drop'));
      page.look('버렸다');
      await page.open();
    });
    expect(only(log, '얹는다').map((args) => (args as unknown[])[0])).toEqual([[], [], [line(1)], []]);
  });

  it('쓰다가 다 지운 장은 묻지 않고 닫는다', async () => {
    await samePen(async (page) => {
      await openWith(page, sheet(1), sheet(2));
      page.ink().write(line(1));
      await page.press(SHEET(1));
      await page.press(SHEET(1));
      await page.press(SHEET(0));
      page.ink().strokes = [];
      await page.press(PEN('cancel'));
      page.look('닫힘');
    });
  });

  it('생산 펜에는 지금 쓰는 중인지를 알려 준다', async () => {
    const log = await samePen(async (page) => {
      const pen = hung.FomsPen as { start(): boolean; cancel(): void; editing(viewer?: unknown): boolean; inking(): boolean };
      const looks = (): void => note(page, [pen.start(), pen.editing(), pen.editing(page.el('[data-pp-viewer]')), pen.editing(document.body), pen.inking()]);
      looks();
      await openWith(page, sheet(1));
      looks();
      page.ink().isWriting = true;
      looks();
      pen.cancel();
      looks();
    });
    expect(only(log, '본다')).toEqual([[false, false, false, false, false], [false, true, true, false, false], [false, true, true, false, true], [false, false, false, false, false]]);
  });
});

describe('저장', () => {
  it('기록 원본과 그림을 함께 보내고, 저장하면 남은 장을 연다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1), sheet(2), sheet(3, { is_image: false }));
      page.ink().write(line(1));
      page.on(SAVE, () => savedReply({ current_key: 'new/1' }));
      page.el(PEN('save')).click();
      page.look('저장하는 중');
      page.el(PEN('save')).click();
      page.el(SHEET(1)).click();
      page.el('[data-pp-tool="text"]').click();
      page.el(PEN('cancel')).click();
      document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      page.el('[data-pp-width-range]').dispatchEvent(new Event('input', { bubbles: true }));
      page.look('저장하는 동안 누른 것은 받지 않는다');
      await calm();
      page.look('다음 장');
      note(page, toast(page));
      await page.press(SHEET(0));
      note(page, page.el('[data-pp-v-img]').getAttribute('src'));
      page.on(SAVE, () => savedReply({ current_key: 'new/1b' }));
      await page.press(PEN('save'));
    });
    const [, first, second] = only(log, '보낸다') as unknown[][];
    expect(first).toEqual([SAVE, [], 'same-origin', undefined, {
      fields: ['payload', 'ink'], ink: 'ink', payload: { key: 'k1', seen_key: 'k1', objects: [line(1)], base_w: 1400, base_h: 990 },
    }]);
    expect(only(log, '파일로 싣는다').slice(0, 2)).toEqual([['payload', 'payload.json'], ['ink', 'ink.png']]);
    expect(second?.[4]).toMatchObject({ payload: { key: 'new/1', seen_key: 'new/1', objects: [line(1)] } });
    expect(only(log, '본다')).toEqual(['최종 도면으로 저장했어요.', '/files/1.png']);
    expect(only(log, '새로 읽는다')).toEqual([]);
  });

  it.each([
    ['마지막 장', [sheet(1), sheet(2, { saved: true }), sheet(3, { is_image: false })], {}],
    ['서버가 넘겨도 된다고 함', [sheet(1), sheet(2)], { handover: { ready: true } }],
  ])('다 저장했으면 화면을 새로 읽는다: %s', async (_, sheets, data) => {
    const log = await samePen(async (page) => {
      await openWith(page, ...sheets);
      page.on(SAVE, () => savedReply(data));
      await page.press(PEN('save'));
      note(page, toast(page));
    });
    expect(only(log, '새로 읽는다')).toHaveLength(1);
    expect(only(log, '본다')).toEqual(['모든 도면을 저장했어요. 화면을 새로 읽어요.']);
  });

  const FAILED = '저장하지 못했어요. 잠시 뒤 다시 눌러 주세요.';
  const REFUSALS: [string, string, () => Response][] = [
    ['연결이 끊김', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.', () => { throw new TypeError('Failed to fetch'); }],
    ['서버가 적은 까닭', '담당만 저장해요', () => reply({ success: false, error: '담당만 저장해요', message: '다른 글' }, 403)],
    ['message 에 적은 까닭', '늦었어요', () => reply({ success: false, error: { code: 'X', message: '묶음' }, message: '늦었어요' }, 409)],
    ['까닭이 묶음', FAILED, () => reply({ success: false, error: { code: 'INTERNAL', message: '묶음' } }, 500)],
    ['부호만 옴', '도면이 바뀌었어요. 화면을 새로 읽어 주세요.', () => reply({ success: false, data: { code: 'DRAWING_NOT_CURRENT' } }, 409)],
    ['바깥 칸의 부호', '도면팀만 최종 도면을 저장할 수 있어요.', () => reply({ success: false, code: 'PEN_FORBIDDEN' }, 403)],
    ['단계가 아님', '지금은 최종 도면을 저장하는 단계가 아니에요. 화면을 새로 읽어 주세요.', () => reply({ data: { code: 'NOT_FINAL_STEP' } }, 409)],
    ['그사이 바뀜', '다른 곳에서 도면이 바뀌었어요. 화면을 새로 읽어 주세요.', () => reply({ data: { code: 'NOTE_CHANGED' } }, 409)],
    ['그림이 아님', '그림 도면만 펜으로 저장할 수 있어요. PDF 는 파일로 올려 주세요.', () => reply({ data: { code: 'NOT_AN_IMAGE' } }, 400)],
    ['보낸 값이 틀림', '보낸 값이 올바르지 않아요.', () => reply({ data: { code: 'BAD_REQUEST' } }, 400)],
    ['기록이 많음', '기록이 너무 많아요. 조금 지우고 다시 저장해 주세요.', () => reply({ data: { code: 'NOTE_TOO_LARGE' } }, 413)],
    ['모르는 부호', FAILED, () => reply({ success: false, data: { code: '?' } }, 400)],
    ['성공이라고 적지 않은 답', FAILED, () => reply({ data: {} })],
    ['성공이라고 적었지만 실패한 답', FAILED, () => reply({ success: true, data: {} }, 500)],
    ['JSON 이 아닌 답', FAILED, () => new Response('<html>', { status: 502 })],
  ];

  describe.each([true, false])('공용 저장이 실려 있음: %s', (hasSender) => {
    it.each(REFUSALS)('저장하지 못하면 까닭을 띄운 채 쓰던 것을 그대로 두고, 다시 누르면 저장한다: %s', async (_, text, answer) => {
      const log = await samePen(async (page) => {
        await openWith(page, sheet(1));
        page.ink().write(line(1));
        page.on(SAVE, answer);
        await page.press(PEN('save'));
        page.look('못 저장');
        vi.advanceTimersByTime(10_000);
        note(page, toast(page));
        page.on(SAVE, () => savedReply());
        await page.press(PEN('save'));
      }, { hasSender });
      expect(only(log, '본다')).toEqual([text]);
      expect(only(log, '새로 읽는다')).toHaveLength(1);
    });
  });

  it('들고 있던 기록을 저장하면 버릴지 묻지 않고 닫는다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1), sheet(2));
      page.ink().write(line(1));
      await page.press(SHEET(1));
      await page.press(SHEET(0));
      page.on(SAVE, () => savedReply());
      await page.press(PEN('save'));
      await page.press(PEN('cancel'));
      note(page, page.el('[data-dw-final-pen]').hidden);
    });
    expect(only(log, '본다')).toEqual([true]);
  });

  it('저장하는 사이 펜 화면이 닫혔으면 늦게 온 답으로 아무것도 하지 않는다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      page.on(SAVE, () => savedReply());
      page.el(PEN('save')).click();
      page.el(PEN('drop')).click();
      await calm();
      note(page, page.el('[data-dw-final-pen]').hidden);
    });
    expect(only(log, '본다')).toEqual([true]);
    expect(only(log, '새로 읽는다')).toEqual([]);
  });

  it('30초가 지나도록 답이 없으면 끊긴 것으로 알린다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      page.on(SAVE, ({ signal }) => new Promise((_, reject) => { signal?.addEventListener('abort', () => reject(new DOMException('', 'AbortError'))); }));
      await page.press(PEN('save'));
      vi.advanceTimersByTime(29_999);
      await calm();
      note(page, toast(page));
      vi.advanceTimersByTime(1);
      await calm();
      note(page, toast(page));
    });
    expect(only(log, '본다')).toEqual(['', '연결이 끊겼어요. 다시 연결되면 한 번 더 눌러 주세요.']);
  });

  it.each([
    ['그림이 비었음', () => Promise.resolve(null)],
    ['그림을 만들지 못함', () => Promise.reject(new Error('canvas'))],
  ])('그림으로 만들지 못하면 보내지 않고 알린다: %s', async (_, picture) => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      page.ink().picture = picture;
      await page.press(PEN('save'));
      note(page, toast(page));
    });
    expect(only(log, '본다')).toEqual([FAILED]);
    expect(only(log, '보낸다')).toHaveLength(1);
  });
});

describe('다른 화면으로 갔다가 돌아오기', () => {
  it('새로 온 단추가 한 번만 움직인다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      await page.press(PEN('cancel'));
      await page.swap();
      await page.open();
      page.look('돌아와서 연 모습');
    });
    expect(only(log, '보낸다')).toHaveLength(2);
    expect(only(log, '받는다')).toHaveLength(10);
  });

  it('쓰던 채로 떠났으면 쓰던 화면이 그대로 살아 있어, 돌아와 새 단추를 눌러도 열리지 않는다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      page.ink().write(line(1));
      await page.swap();
      await page.open();
      page.look('돌아와서 누른 모습');
      const pen = hung.FomsPen as { editing(): boolean };
      note(page, pen.editing());
      document.body.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape', bubbles: true }));
      note(page, pen.editing());
    });
    expect(only(log, '본다')).toEqual([true, true]);
    expect(only(log, '판을 만든다')).toHaveLength(1);
  });

  it('저장하는 사이 떠나도 답이 오면 하던 일을 마저 한다', async () => {
    const log = await samePen(async (page) => {
      await openWith(page, sheet(1));
      let send = (): void => undefined;
      page.on(SAVE, () => new Promise((resolve) => { send = () => resolve(savedReply()); }));
      await page.press(PEN('save'));
      await page.swap();
      send();
      await calm();
    });
    expect(only(log, '새로 읽는다')).toHaveLength(1);
  });

  it('생산 펜이 먼저 실린 탭에서는 그 이름을 덮지 않는다', async () => {
    const theirs = { inking: () => false };
    const log = await samePen(async (page) => {
      await page.swap();
      delete hung.FomsDrawingFinalPen;
      hung.FomsPen = theirs;
      hung.FomsPartsZoom = { refit: () => undefined };
      await page.swap();
      note(page, hung.FomsPen === theirs);
      await openWith(page, sheet(1));
      note(page, Object.keys(hung.FomsPartsZoom as object));
    });
    expect(only(log, '본다')).toEqual([true, ['refit']]);
  });
});
