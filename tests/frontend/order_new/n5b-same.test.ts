// @vitest-environment happy-dom
/** 같은 고객 안내가 옛 스크립트와 똑같이 움직이는지 본다. */
import { describe, it, vi } from 'vitest';
import { same, type Ui } from './n5b-run';

type Plan = { status?: number; type?: string; body?: unknown; broken?: boolean; down?: boolean; hold?: boolean };
const orders = [
  { order_id: 7, stage_label: '실측', construction_dates: ['2026-03-04', '2026-3-5T00', '미정', null], address: '서울', url: '/o/7', mobile_url: '/m/7' },
  { order_id: 'a8', construction_dates: 'x', url: '/o/8' },
  { order_id: 9 },
];
const ok = (data: unknown = { orders, more: '2' }): Plan => ({ body: { success: true, data } });

function server(log: unknown[], plans: Plan[]) {
  const held: (() => void)[] = [];
  vi.stubGlobal('fetch', vi.fn((url: string, init: RequestInit) => {
    log.push(['fetch', url, init]);
    const plan = plans.shift() ?? ok();
    if (plan.down && !plan.hold) return Promise.reject(new Error('down'));
    const response = {
      status: plan.status ?? 200,
      ok: (plan.status ?? 200) < 300,
      headers: { get: () => (plan.type === '' ? null : plan.type ?? 'application/json; charset=utf-8') },
      json: () => (plan.broken ? Promise.reject(new Error('x')) : Promise.resolve(plan.body ?? null)),
    };
    if (!plan.hold) return Promise.resolve(response);
    return new Promise((resolve, reject) => held.push(() => (plan.down ? reject(new Error('down')) : resolve(response))));
  }));
  return held;
}

async function visit(ui: Ui, phone: string, address = '', step = '4') {
  const root = document.getElementById('foms-wizard-root')!;
  root.setAttribute('data-current-step', '3');
  await ui.wait();
  (document.getElementById('wiz-phone') as HTMLInputElement).value = phone;
  (document.getElementById('wiz-address') as HTMLInputElement).value = address;
  root.setAttribute('data-current-step', step);
  await ui.wait();
  ui.shot(`${phone}/${address}`);
}

describe('같은 고객 안내', () => {
  it('묻고 보여 주고, 같은 입력은 다시 묻지 않는다', async () => {
    await same('same', () => {}, async (ui) => {
      server(ui.log, [ok(), ok({ orders: [orders[2]], more: 0 }), ok({ orders: [] }), ok(), ok({ orders: 'x' }), ok(null), ok({ orders, more: 'x' })]);
      await visit(ui, ' 010 ', ' 서울 ');
      await visit(ui, '010', '서울');
      await visit(ui, '011');
      await visit(ui, '012');
      await visit(ui, '013', '', '2');
      await visit(ui, '013');
      await visit(ui, '014');
      await visit(ui, '015');
      await visit(ui, '016');
      await visit(ui, '', '부산');
      await visit(ui, '', '');
    });
  });

  it('실패한 답은 감추고 다음에는 다시 묻는다', async () => {
    for (const bad of [{ status: 500, body: { success: true, data: { orders } } }, { body: { success: false } }, { down: true }]) {
      await same('same', () => {}, async (ui) => {
        server(ui.log, [ok(), bad]);
        await visit(ui, '010');
        await visit(ui, '011');
        await visit(ui, '012');
      });
    }
  });

  it('막힌 역할이면 다시 묻지 않고, 화면을 새로 열면 다시 묻는다', async () => {
    for (const bad of [{ status: 403 }, { ...ok(), type: 'text/html' }, { type: '' }, { broken: true }, { body: null }]) {
      await same('same', () => {}, async (ui) => {
        server(ui.log, [ok(), bad]);
        await visit(ui, '010');
        await visit(ui, '011');
        await visit(ui, '012');
        await ui.again();
        await visit(ui, '012');
      });
    }
  });

  it('늦게 온 옛 답은 버린다', async () => {
    for (const late of [ok({ orders: [orders[2]] }), { down: true }, { status: 403 }]) {
      await same('same', () => {}, async (ui) => {
        const held = server(ui.log, [{ ...late, hold: true }, ok()]);
        await visit(ui, '010');
        await visit(ui, '011');
        held.forEach((release) => release());
        await ui.wait();
        ui.shot('늦은 답');
        await visit(ui, '012');
      });
    }
  });

  it('앞 화면에서 늦게 온 답은 새 화면에 그리지 않는다', async () => {
    await same('same', () => {}, async (ui) => {
      const held = server(ui.log, [{ ...ok(), hold: true }]);
      await visit(ui, '010');
      await ui.again();
      held.forEach((release) => release());
      await ui.wait();
      ui.shot('늦은 답');
    });
  });

  it('들어올 때 이미 마지막 단계이거나 주소가 없는 자리', async () => {
    const last = () => {
      document.getElementById('foms-wizard-root')!.setAttribute('data-current-step', '4');
      (document.getElementById('wiz-phone') as HTMLInputElement).value = '010';
      vi.stubGlobal('fetch', vi.fn(() => Promise.reject(new Error('down'))));
    };
    await same('same', last, async () => {});
    await same('same', () => { last(); document.getElementById('foms-wizard-same-customer')!.removeAttribute('data-lookup-url'); }, async () => {});
    await same('same', () => { last(); document.getElementById('foms-wizard-same-customer')!.remove(); }, async () => {});
  });
});
