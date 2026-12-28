/** 추천받은 AS 를 넣고 빼고 지도로 보는 일이 옛 화면과 같은지 본다. */
import { describe, expect, it, vi } from 'vitest';
import type { Reply } from '../../support/server';
import { cut, json, page } from '../../support/server';
import type { Seen, Watch } from '../watched';
import { useHandClock } from '../watched';
import { APPLY, APPLY_BUTTON, ASK, CANCEL, answer, found, names, openWindow, play, screen, swap, table, target } from './scenes';

useHandClock();

const DONE: Reply = () => json({ success: true });
const MAY_FORCE: Reply = () => json({ success: false, message: '이미 일정이 있습니다(force)' }, 409);

interface Pressing {
  route?: string;
  reply?: Reply;
  more?: object;
  confirms?: boolean;
  press?: string;
  then?: (watch: Watch) => Promise<void>;
}

/** 추천을 받아 놓고 단추 하나를 누른다. */
function pressOn({ route = APPLY, reply = DONE, more = {}, confirms, press = APPLY_BUTTON, then }: Pressing): Promise<Seen> {
  const linked = [{ as_order_id: 5, as_info_id: null, customer_name: '이영희', applied_date: '2026-12-16' }];
  return play({
    markup: screen(table([1])),
    confirms,
    answers: (server) => {
      server.on(ASK, answer([target(1, { linked_as_schedules: linked, recommendations: [found(11, more)] })]));
      server.on(route, reply);
    },
    act: async (watch) => {
      await openWindow(watch);
      await watch.press(press);
      await then?.(watch);
    },
  });
}

describe('넣기', () => {
  it('넣고 나면 단추를 잠그고 화면을 새로 받는다', async () => {
    const seen = await pressOn({});
    expect(seen.requests[1]?.body).toEqual({ shipment_order_id: 1, as_order_id: 11, as_info_id: 7, force: false });
    expect(seen.html).toContain('추가 완료');
    expect(names(seen)).toContain('navigate');
  });

  it('AS 줄 번호가 없으면 null 을 보낸다', async () => {
    const seen = await pressOn({ more: { as_info_id: null } });
    expect(seen.requests[1]?.body).toMatchObject({ as_info_id: null });
  });

  it('방문일이 있으면 묻고 덮어쓴다', async () => {
    const seen = await pressOn({ more: { already_scheduled: true } });
    expect(seen.requests[1]?.body).toMatchObject({ force: true });
  });

  it('방문일이 있는데 그만두면 보내지 않는다', async () => {
    const seen = await pressOn({ more: { already_scheduled: true }, confirms: false });
    expect(seen.requests).toHaveLength(1);
  });

  it('서버가 덮어쓸지 물으면 묻고 다시 보낸다', async () => {
    const seen = await pressOn({ reply: (sent) => ((sent.body as { force: boolean }).force ? DONE(sent) : MAY_FORCE(sent)) });
    expect(seen.requests).toHaveLength(3);
    expect(seen.html).toContain('추가 완료');
  });

  it('덮어쓰기까지 거절되면 까닭을 적고 더 묻지 않는다', async () => {
    const seen = await pressOn({ reply: MAY_FORCE });
    expect(names(seen).filter((name) => name === 'confirm')).toHaveLength(1);
    expect(seen.html).toContain('<div class="js-asrec-err text-danger mt-1">이미 일정이 있습니다(force)</div>');
  });

  it('덮어쓰기를 그만두면 까닭도 적지 않는다', async () => {
    const seen = await pressOn({ reply: MAY_FORCE, confirms: false });
    expect(seen.requests).toHaveLength(2);
    expect(seen.html).toContain('<div class="js-asrec-err text-danger mt-1"></div>');
  });

  it.each([
    ['다른 까닭의 409', () => json({ success: false, message: '다른 출고에 연결됨' }, 409)],
    ['force 가 든 400', () => json({ success: false, message: 'force 값이 틀림' }, 400)],
    ['까닭 없는 실패', () => json({ success: false }, 500)],
    ['로그인 화면', () => page(200)],
    ['끊김', () => cut],
  ] as [string, Reply][])('%s 은 카드에 적는다', async (_name, reply) => {
    const seen = await pressOn({ reply });
    expect(seen.html).toMatch(/js-asrec-err text-danger mt-1">[^<]+</);
    expect(names(seen)).not.toContain('navigate');
  });

  it('카드에 적을 자리가 없으면 끊김은 알림 창으로 알린다', async () => {
    const seen = await pressOn({
      reply: () => cut,
      then: (watch) => watch.step(() => { watch.find('.js-asrec-err').remove(); watch.find(APPLY_BUTTON).click(); }),
    });
    expect(seen.calls).toContainEqual(['alert', '적용 중 오류가 발생했습니다 (Failed to fetch)']);
  });

  it('이미 넣은 것은 눌러도 보내지 않는다', async () => {
    const seen = await pressOn({ more: { linked_from_shipment_order_id: 3 } });
    expect(seen.requests).toHaveLength(1);
  });

  it('셸이 없으면 새로 고친다', async () => {
    const seen = await pressOn({ reply: (sent) => { Reflect.deleteProperty(window, 'FOMS_ERP_SHELL'); return DONE(sent); } });
    expect(names(seen)).toContain('reload');
  });
});

it('단추를 듣는 다른 것이 누름을 막아도 먼저 받는다', async () => {
  const seen = await pressOn({
    press: '#shipment-as-rec-status',
    then: async (watch) => {
      watch.find(APPLY_BUTTON).addEventListener('click', (event) => event.stopPropagation());
      await watch.press(APPLY_BUTTON);
    },
  });
  expect(seen.requests).toHaveLength(2);
});

describe('빼기', () => {
  const cancel = (reply: Reply, confirms = true): Promise<Seen> => pressOn({ route: CANCEL, press: '.js-shipment-as-rec-cancel', reply, confirms });

  it('묻고 뺀 뒤 화면을 새로 받는다', async () => {
    const seen = await cancel(DONE);
    expect(seen.requests[1]?.body).toEqual({ shipment_order_id: 1, as_order_id: 5, as_info_id: null });
    expect(names(seen)).toContain('navigate');
  });

  it('그만두면 보내지 않는다', async () => {
    expect((await cancel(DONE, false)).requests).toHaveLength(1);
  });

  it.each([
    ['까닭이 온 실패', () => json({ success: false, message: '이미 끝난 AS' }, 409), '이미 끝난 AS'],
    ['까닭 없는 실패', () => json({ success: false }, 500), '삭제 실패'],
    ['로그인 화면', () => page(200), '서버 응답 오류 (200)'],
  ] as [string, Reply, string][])('%s 는 알림 창으로 알린다', async (_name, reply, text) => {
    expect((await cancel(reply)).calls).toContainEqual(['alert', text]);
  });
});

describe('화면을 새로 받은 뒤', () => {
  const again = screen(table([1, 2]));

  it('넣은 뒤면 열린 창을 지키고 내용만 한 번 다시 받는다', async () => {
    const seen = await pressOn({
      then: async (watch) => {
        await watch.step(() => { watch.find('#shipmentAsRecommendModal').dataset.kept = 'yes'; swap(again); });
        await watch.wait(500);
      },
    });
    expect(seen.requests).toHaveLength(3);
    expect(seen.html.match(/id="shipmentAsRecommendModal"/g)).toHaveLength(1);
    expect(seen.html).toContain('data-kept="yes"');
  });

  it('넣은 것이 없으면 열린 창을 그대로 둔다', async () => {
    const seen = await play({
      markup: screen(table([1])),
      answers: (server) => server.on(ASK, answer([target(1)])),
      act: async (watch) => { await openWindow(watch); await watch.step(() => swap(again)); },
    });
    expect(seen.requests).toHaveLength(1);
  });

  it('닫힌 창은 새 창으로 바꾸고 다시 받지 않는다', async () => {
    const seen = await pressOn({
      then: (watch) => watch.step(() => { watch.find('#shipmentAsRecommendModal').classList.remove('show'); swap(again); }),
    });
    expect(seen.requests).toHaveLength(2);
    expect(seen.html).not.toContain('AS #11');
  });

  it('지도 창은 열려 있어도 새 창으로 바꾼다', async () => {
    const seen = await pressOn({
      then: (watch) => watch.step(() => {
        const map = watch.find('#scheduleMapModal');
        map.classList.add('show');
        map.dataset.kept = 'yes';
        swap(again);
      }),
    });
    expect(seen.html.match(/id="scheduleMapModal"/g)).toHaveLength(1);
    expect(seen.html).not.toContain('data-kept="yes"');
  });
});

describe('지도', () => {
  const MAP = '.js-shipment-as-rec-map';

  it('두 집의 자리와 거리 글을 넘긴다', async () => {
    const seen = await pressOn({ press: MAP });
    expect(seen.calls.slice(-1)).toEqual([['map', true, {
      ref: { lat: 37.4, lng: 126.7, address: '인천 1' },
      target: { lat: 37.5, lng: 127.1, address: '서울 "가" <1>', name: '김철수' },
      scoreText: '3.2km',
    }]]);
  });

  it('지도 스크립트가 없으면 아무 일이 없다', async () => {
    const seen = await pressOn({
      press: '#shipment-as-rec-status',
      then: async (watch) => { Reflect.deleteProperty(window, 'FOMS_SCHEDULE_MAP'); await watch.press(MAP); },
    });
    expect(names(seen)).not.toContain('map');
  });

  it('추천 창 밖의 같은 단추는 건드리지 않는다', async () => {
    const outside = vi.fn();
    await pressOn({
      press: '#shipment-as-rec-status',
      then: (watch) => watch.step(() => {
        document.body.insertAdjacentHTML('beforeend', `<button class="${MAP.slice(1)}" id="outside"></button>`);
        watch.find('#outside').addEventListener('click', (event) => outside(event.defaultPrevented));
        watch.find('#outside').click();
      }),
    });
    expect(outside.mock.calls).toEqual([[false], [false]]);
  });
});

it('창을 연 채 다른 탭으로 가도 지도 · 삭제 · 추가가 눌린다', async () => {
  const linked = { as_order_id: 5, as_info_id: null, customer_name: '이영희', applied_date: '2026-12-16' };
  const seen = await play({
    markup: screen(table([1])),
    answers: (server) => {
      server.on(ASK, answer([target(1, { linked_as_schedules: [linked] })]));
      for (const route of [APPLY, CANCEL]) server.on(route, DONE);
    },
    act: async (watch) => {
      await openWindow(watch);
      await watch.step(() => swap('<p>다른 화면</p>'));
      for (const button of ['.js-shipment-as-rec-map', '.js-shipment-as-rec-cancel', APPLY_BUTTON]) await watch.press(button);
    },
  });
  expect(names(seen)).toContain('map');
  expect(seen.requests.map(({ method, path }) => `${method} ${path}`)).toEqual(expect.arrayContaining([CANCEL, APPLY]));
});
