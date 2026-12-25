/** 휴대폰 세부 창에서는 상차지를 골라 두었다가 [저장]을 눌러 한 번에 보낸다. */
import { describe, expect, it } from 'vitest';
import { comeBack, goElsewhere } from '../leaving';
import { startItemLoad } from '../../../../frontend/ship_board/item-load/pick';
import { settled } from '../../support/screen';
import { cut, delayed, json, startServer } from '../../support/server';
import { SAVE, allOf, bothOf, chip, named, phone, pickOf, saved, turnedOn, useLoadScreens } from './scenes';

const run = useLoadScreens();
const PRESS_SAVE = '[data-load-save]';

describe('휴대폰 세부 창', () => {
  it('고르면 칠해만 두고 합계와 안내를 바꾼다', async () => {
    const seen = await run(phone([['a', 1], ['b', 1]]), async (watch) => {
      await watch.press(pickOf('b', 2));
      await watch.press(pickOf('a', 2));
      await watch.press(bothOf('a'));
      await watch.press(bothOf('a'));
      await watch.press(allOf(1));
    });
    const sums = seen.steps.map((step) => /data-load-sum="">([^<]*)</.exec(step)?.[1]);
    expect(sums).toEqual(['', '두 곳 들러요', '2공장 한 곳', '두 곳 들러요', '두 곳 들러요', '1공장 한 곳']);
    const notes = seen.steps.map((step) => /data-load-note="" hidden/.test(step));
    expect(notes).toEqual([true, false, false, false, false, true]);
    expect(seen.requests).toEqual([]);
  });

  it('[저장]은 달라진 제품만 보내고, 알린 뒤 창을 닫고 하루 요약을 고친다', async () => {
    const seen = await run(phone([['a', 1], ['b', 1]]), async (watch) => {
      await watch.press(pickOf('b', 2));
      await watch.press(PRESS_SAVE);
    }, (server) => server.on(SAVE, () => saved({ a: 1, b: 2 })));
    expect(seen.requests).toMatchObject([{ body: { item_load: { b: 2 }, settings_version: 7 } }]);
    expect(named(seen, 'toast')).toEqual([['상차지를 바꿨어요']]);
    expect(named(seen, '닫음')).toHaveLength(1);
    expect(seen.html).toContain(`상차 ${chip(1)} <b>2건</b><i aria-hidden="true">·</i> ${chip(2)} <b>1건</b><i aria-hidden="true">·</i><span class="ship-ph-sum__mix"><span class="ship-ph-sum__dot" aria-hidden="true"></span>두 곳 <b>1</b></span>`);
    expect(seen.html).not.toContain('data-load-orig');
  });

  it('들르는 곳이 한 곳뿐이면 요약에 그곳만 적는다', async () => {
    const seen = await run(phone([['a', 2]]), async (watch) => {
      await watch.press(pickOf('a', 1));
      await watch.press(PRESS_SAVE);
    }, (server) => server.on(SAVE, () => saved({ a: 1 })));
    expect(seen.html).toContain(`data-ship-day-load="">상차 ${chip(1)} <b>2건</b></span>`);
  });

  it('바꾼 것이 없으면 닫기만 한다', async () => {
    const seen = await run(phone([['a', 1]]), async (watch) => {
      await watch.press(PRESS_SAVE);
      await watch.press(pickOf('a', 2));
      await watch.press(pickOf('a', 1));
      await watch.press(PRESS_SAVE);
    });
    expect(seen.requests).toEqual([]);
    expect(named(seen, '닫음')).toHaveLength(2);
  });

  it.each([
    ['거절', json({ success: false, message: '이미 나간 주문이에요' }), '저장하지 못했어요. 이미 나간 주문이에요'],
    ['다른 사람이 먼저 바꿈', json({}, 409), '다른 사람이 먼저 바꿨어요. 새로 고친 뒤 다시 골라 주세요.'],
    ['끊김', cut, '연결이 끊겨 저장하지 못했어요. 연결을 확인하고 다시 눌러 주세요.'],
  ])('저장하지 못하면 창 안에 까닭을 적고 처음 값으로 되돌린다: %s', async (_, reply, text) => {
    const answers = [reply, saved({ a: 2, b: 12 })];
    const seen = await run(phone([['a', 1], ['b', 12]]), async (watch) => {
      answers.splice(0, 2, reply, saved({ a: 2, b: 12 }));
      await watch.press(pickOf('a', 2));
      await watch.press(pickOf('b', 1));
      await watch.press(PRESS_SAVE);
      await watch.press(pickOf('a', 2));
      await watch.press(PRESS_SAVE);
    }, (server) => server.on(SAVE, () => answers.shift() ?? reply));
    expect(seen.steps[3]).toContain(`data-load-msg="" role="alert">${text}</p>`);
    expect(turnedOn(seen.steps[3] ?? '')).toEqual(['a:1', 'b:1', 'b:2']);
    expect(seen.html).toMatch(/data-load-msg="" role="alert" hidden=""><\/p>/);
    expect(seen.requests).toMatchObject([{ body: { item_load: { a: 2, b: 1 } } }, { body: { item_load: { a: 2 } } }]);
    expect(named(seen, '닫음')).toHaveLength(1);
  });

  it('저장하는 동안 다시 누른 [저장]은 보내지 않는다', async () => {
    let first = delayed();
    const seen = await run(phone([['a', 1]]), async (watch) => {
      first = delayed();
      await watch.press(pickOf('a', 2));
      await watch.press(PRESS_SAVE);
      await watch.press(PRESS_SAVE);
      await watch.step(() => first.send(saved({ a: 2 })));
    }, (server) => server.on(SAVE, () => first.reply));
    expect(seen.requests).toHaveLength(1);
    expect(named(seen, '닫음')).toHaveLength(1);
  });

  it('감싼 칸에 저장 방식이 없어도 휴대폰 단추는 바로 저장하지 않는다', async () => {
    const seen = await run(phone([['a', 1], ['b', 1]], { attrs: '', message: false }), async (watch) => {
      await watch.press(pickOf('a', 2));
      await watch.press(allOf(2));
    });
    expect(seen.requests).toEqual([]);
    expect(turnedOn(seen.html)).toEqual(['a:1', 'b:1']);
  });

  it('글 자리가 없으면 알림으로 띄운다', async () => {
    const seen = await run(phone([['a', 1]], { message: false }), async (watch) => {
      await watch.press(pickOf('a', 2));
      await watch.press(PRESS_SAVE);
    }, (server) => server.on(SAVE, () => json({}, 403)));
    expect(named(seen, 'toast')).toEqual([['상차지를 바꿀 권한이 없어요.']]);
  });
});

it('다른 탭에서도 남은 서랍의 상차가 눌리고, 새 출고 화면이 오면 그만 듣는다', async () => {
  const server = startServer();
  document.body.innerHTML = phone([['a', 1]]);
  const root = document.body.firstElementChild as HTMLElement;
  startItemLoad(root);
  const drawer = document.createElement('aside');
  drawer.innerHTML = root.innerHTML;
  document.body.append(drawer);
  const press = async (step: number): Promise<void> => {
    drawer.querySelector<HTMLElement>(pickOf('a', step))?.click();
    await settled();
  };
  goElsewhere(root);
  await press(2);
  expect(turnedOn(drawer.innerHTML)).toEqual(['a:2']);
  const sent = server.requests.length;
  comeBack();
  await press(1);
  expect(turnedOn(drawer.innerHTML)).toEqual(['a:2']);
  expect(server.requests).toHaveLength(sent);
  document.body.innerHTML = '';
});
