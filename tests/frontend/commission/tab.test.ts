/** 영업 수수료 탭의 표: 옛 스크립트와 새 스크립트에 같은 일을 시키고, 화면 글 · 칸의 값 · 커서 · 보낸 요청이 같은지 견준다. */

import { expect, it } from 'vitest';
import { need, setShell, settled } from '../support/screen';
import { cut, delayed, json, page, type Sent } from '../support/server';
import {
  bad, basis, change, enter, expectSame, good, inputOf, keep, PEOPLE, PERSON, PUT, RATE, ROW, ROWS, savedRow,
} from './support';

const putBodies = (sent: Sent[]) => sent.filter((each) => each.method === 'PUT').map((each) => each.body as Record<string, unknown>);

it('모든 모양의 줄과 합계와 비슷한 이름을 같게 그린다', () => expectSame(async () => undefined));

it('탭이 열리기 전에는 받지 않고, 열리면 한 번만 받는다', async () => {
  const sent = await expectSame(async (root, server, shell) => {
    keep(root);
    expect(server.requests).toEqual([]);
    for (const tab of ['commission', 'summary', 'commission']) {
      setShell(shell, { tab });
      await settled();
    }
  }, { tab: 'summary' });
  expect(sent).toHaveLength(3);
});

it('프리랜서가 없을 때와 못 받았을 때. 못 받으면 탭을 다시 열 때 받는다', async () => {
  await expectSame(async () => undefined, { setup: (server) => server.on(PEOPLE, () => good({ freelancers: [] })) });
  for (const answer of [bad(403, null), bad(500, '서버가 바빠요.'), page(502), cut, json({ success: false, message: '안 돼요.' })]) {
    await expectSame(async (root, server, shell) => {
      keep(root);
      server.on(PEOPLE, () => good({ freelancers: [PERSON], default_month: '2026-10' }));
      setShell(shell, { tab: 'summary' });
      await settled();
      setShell(shell, { tab: 'commission' });
    }, { setup: (server) => server.on(PEOPLE, () => answer) });
  }
});

it('줄을 못 받았거나 없을 때', async () => {
  for (const answer of [bad(400, '달이 틀렸어요.'), page(500), cut, good({ rows: [] }), good({})]) {
    await expectSame(async (root) => {
      keep(root);
      await basis(root, 'measurement');
    }, { setup: (server) => server.on(ROWS, () => answer) });
  }
});

it('사람 · 달 · 기준을 바꾼다', () => expectSame(async (root) => {
  await basis(root, 'measurement');
  await basis(root, 'measurement');
  await change(root, need<HTMLSelectElement>(root, '[data-settlement-cm-user]'), '13');
  const month = need<HTMLInputElement>(root, '[data-settlement-cm-month]');
  await change(root, month, '');
  await change(root, month, '2026-09');
  await basis(root, 'completion');
}));

it('늦게 온 옛 답은 버린다', async () => {
  for (const late of [good({ rows: [{ ...ROW, order_id: 999 }] }), bad(500, '늦은 실패'), cut]) {
    await expectSame(async (root, server) => {
      const slow = delayed();
      server.on(ROWS, () => slow.reply);
      await basis(root, 'measurement');
      server.on(ROWS, () => good({ rows: [ROW] }));
      await basis(root, 'completion');
      slow.send(late);
    });
  }
});

it('칸을 고치면 그 칸만 보내고 줄을 바꿔 그린다', () => expectSame(async (root, server) => {
  server.on(PUT(101), () => savedRow(101, { install_cost: 200000, commission: 35000 }));
  server.on(PUT(102), () => savedRow(102, { rate_override_bp: 450, rate_bp: 450, state: 'DONE', commission: 9000 }));
  await change(root, inputOf(root, 101), ' 200,000원 ');
  await change(root, inputOf(root, 102, RATE), '4.5%');
  await change(root, inputOf(root, 102, RATE), '4.50');
}));

it('바뀐 것이 없거나 틀린 값은 보내지 않는다', async () => {
  const sent = await expectSame(async (root) => {
    await change(root, inputOf(root, 101), '150,000');
    await change(root, inputOf(root, 103), '');
    for (const value of ['가', '-1', '1.5', '1000000000001']) await change(root, inputOf(root, 101), value);
    for (const value of ['100.01', '3.255', '나']) await change(root, inputOf(root, 102, RATE), value);
    await change(root, inputOf(root, 101), '150000');
  });
  expect(sent.filter((each) => each.method === 'PUT')).toEqual([]);
});

it('시공비는 1조 원까지만 보낸다', async () => {
  const sent = await expectSame(async (root, server) => {
    server.on(PUT(101), () => savedRow(101, { install_cost: 1000000000000 }));
    await change(root, inputOf(root, 101), '1000000000001');
    await change(root, inputOf(root, 101), '1000000000000');
  });
  expect(putBodies(sent).map((body) => body.install_cost)).toEqual([1000000000000]);
});

it('줄 없이 판 번호만 온 답이면, 모아 둔 값을 그 번호로 이어 보낸다', async () => {
  const sent = await expectSame(async (root, server) => {
    const slow = delayed();
    server.on(PUT(101), () => slow.reply);
    await change(root, inputOf(root, 101), '1000');
    await change(root, inputOf(root, 101), '2000');
    server.on(PUT(101), () => savedRow(101, { install_cost: 2000 }));
    slow.send(good({ input: { version: 8 } }));
  });
  expect(putBodies(sent).map((body) => body.version)).toEqual([2, 8]);
});

it('Enter 는 저장하고 다음 줄의 같은 칸으로 간다', () => expectSame(async (root, server) => {
  server.on(PUT(101), () => savedRow(101, { install_cost: 1000 }));
  server.on(PUT(102), () => savedRow(102, { install_cost: 2000 }));
  await enter(root, inputOf(root, 101), '1000', { isComposing: true });
  await enter(root, inputOf(root, 101), '1000');
  await enter(root, inputOf(root, 102), '2000');
  await enter(root, inputOf(root, 106), '150000');
}));

it('저장이 거절되거나 끊기면 칸에 표시하고, 같은 값을 다시 보낸다', async () => {
  for (const answer of [bad(400, '너무 커요.'), bad(403, null), bad(500, null), page(502), cut]) {
    await expectSame(async (root, server) => {
      server.on(PUT(101), () => answer);
      await change(root, inputOf(root, 101), '1000');
      server.on(PUT(101), () => savedRow(101, { install_cost: 1000 }));
      await change(root, inputOf(root, 101), '1000');
    });
  }
});

it('409 는 지금 값으로 바꾸고 모은 값을 버린다', async () => {
  for (const data of [{ current: { ...ROW, install_cost: 777, input_version: 9, drawings: undefined } }, null]) {
    await expectSame(async (root, server) => {
      const slow = delayed();
      server.on(PUT(101), () => slow.reply);
      await change(root, inputOf(root, 101), '1000');
      await change(root, inputOf(root, 101), '2000');
      slow.send(bad(409, '겹침', data));
      await settled();
      keep(root);
      server.on(PUT(101), () => savedRow(101, { install_cost: 1000 }));
      await change(root, inputOf(root, 101), '1000');
    });
  }
});

it('한 주문의 저장은 하나씩 보내고, 앞 답의 판 번호로 이어 보낸다', async () => {
  const sent = await expectSame(async (root, server) => {
    const slow = delayed();
    server.on(PUT(102), () => slow.reply);
    server.on(PUT(101), () => savedRow(101, { install_cost: 5 }));
    await change(root, inputOf(root, 102), '1000');
    await change(root, inputOf(root, 102, RATE), '4');
    await change(root, inputOf(root, 102), '3000');
    await change(root, inputOf(root, 101), '5');
    server.on(PUT(102), () => savedRow(102, { install_cost: 3000, rate_override_bp: 400, input_version: 4 }));
    slow.send(savedRow(102, { install_cost: 1000 }));
  });
  expect(sent.filter((each) => each.method === 'PUT')).toHaveLength(3);
});

it('저장 답이 와도 커서와 아직 안 보낸 글자는 남는다', () => expectSame(async (root, server) => {
  const slow = delayed();
  server.on(PUT(102), () => slow.reply);
  await change(root, inputOf(root, 102), '1000');
  const rate = inputOf(root, 102, RATE);
  rate.focus();
  rate.value = '7';
  slow.send(savedRow(102, { install_cost: 1000 }));
}));

it('답에 줄이 없으면 표를 다시 받는다', () => expectSame(async (root, server) => {
  server.on(PUT(101), () => good({ input: { version: 8 } }));
  await change(root, inputOf(root, 101), '1000');
  server.on(PUT(101), () => good({}));
  await change(root, inputOf(root, 101), '2000');
}));

it('저장하는 사이 실측일 기준으로 바꾸면 줄을 끼워 넣지 않는다', () => expectSame(async (root, server) => {
  const slow = delayed();
  server.on(PUT(101), () => slow.reply);
  await change(root, inputOf(root, 101), '1000');
  await basis(root, 'measurement');
  slow.send(good({ row: { ...ROW, install_cost: 1000 }, input: { version: 3 } }));
}));
