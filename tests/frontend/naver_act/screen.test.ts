/** 셸이 화면을 갈아 끼울 때. 발송은 되돌릴 수 없어 한 번 누르면 한 번만 보내야 한다. */

import { afterEach, expect, it, vi } from 'vitest';
import { DESK_STRIP, RETRY, RUN, state, strip } from './parts';
import { asksOf, HOME, ok, OLD_MARK, same, SEND, STATE } from './twin';

const ONE = `POST ${HOME}12/fulfillment`;
const answers = { [SEND]: ok({ queued: 3 }), [ONE]: ok({}), [STATE]: state({ day_rows: [{ link_id: 11, state: 'sent', sent_at: '12:01' }] }) };

afterEach(() => {
  Reflect.deleteProperty(window, OLD_MARK);
  vi.unstubAllGlobals();
  document.body.innerHTML = '';
});

it('나갔다 여러 번 돌아와도 한 번만 보낸다', async () => {
  const seen = await same({ html: strip(), answers }, async (side) => {
    for (let times = 0; times < 3; times += 1) {
      await side.swap('<p>다른 화면</p>');
      await side.swap(strip());
      await side.run();
    }
    await side.click(RUN);
    await side.click(RETRY);
  });
  expect(asksOf(seen, SEND)).toHaveLength(1);
  expect(asksOf(seen, ONE)).toHaveLength(1);
});

it.each([RUN, RETRY])('나갔다 여러 번 돌아온 뒤 그만두면 다시 묻지 않는다: %s', async (button) => {
  const seen = await same({ html: strip(), answers, confirms: [false] }, async (side) => {
    for (let times = 0; times < 3; times += 1) {
      await side.swap(strip());
      await side.run();
    }
    await side.click(button);
  });
  expect(seen).toHaveLength(1);
});

it('같은 화면에서 스크립트가 두 번 돌아도 한 번만 보낸다', async () => {
  const seen = await same({ html: strip(), answers }, async (side) => {
    await side.run();
    await side.click(RUN);
  });
  expect(asksOf(seen, SEND)).toHaveLength(1);
});

it('스크립트가 2초 늦게 와도 단추가 움직인다', async () => {
  const seen = await same({ html: strip(), answers, isLate: true }, async (side) => {
    await side.wait(2000);
    await side.run();
    await side.click(RUN);
  });
  expect(asksOf(seen, SEND)).toHaveLength(1);
});

it('지켜보는 동안 나갔다 오면 새로 그린 줄을 고친다', async () => {
  await same({ html: strip(), answers }, async (side) => {
    await side.click(RUN);
    await side.swap('<p>다른 화면</p>');
    await side.wait(3000);
    await side.swap(strip());
    await side.run();
    await side.wait(3000);
    expect(document.querySelector('[data-naver-dispatch-row="11"]')?.textContent).toContain('발송됨12:01');
  });
});

it('작업대의 띠에서도 같다', async () => {
  const seen = await same({ html: DESK_STRIP, answers }, async (side) => {
    await side.click(RUN);
    await side.click(RETRY);
    await side.wait(6000);
  });
  expect(asksOf(seen, SEND)).toHaveLength(1);
  expect(asksOf(seen, ONE)).toHaveLength(1);
});

it.each([[RUN, SEND], [RETRY, ONE]])('작업대가 화면을 새로 받아 띠를 다시 그린 뒤에도 눌린다: %s', async (button, address) => {
  const seen = await same({ html: DESK_STRIP, answers }, async (side) => {
    await side.swap(DESK_STRIP);
    await side.click(button);
  });
  expect(asksOf(seen, address)).toHaveLength(1);
});

it('띠가 없는 화면에서는 아무 일도 없다', async () => {
  expect(await same({ html: '<p>다른 화면</p>' }, (side) => side.click('p'))).toEqual([]);
});

it('옛 스크립트가 남은 탭은 새로 읽고, 단추를 켜지 않는다', async () => {
  const reload = vi.fn();
  const confirm = vi.fn();
  vi.stubGlobal('location', { reload });
  vi.stubGlobal('confirm', confirm);
  Object.assign(window, { [OLD_MARK]: true });
  document.body.innerHTML = strip();
  vi.resetModules();
  await import('../../../frontend/naver_act/main');
  document.querySelector<HTMLElement>(RUN)?.click();
  expect(reload).toHaveBeenCalledTimes(1);
  expect(confirm).not.toHaveBeenCalled();
});
