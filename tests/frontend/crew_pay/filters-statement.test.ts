/** 명세서 그림을 그리는 차례와 값, 내려받는 파일의 이름과 차례가 옛것과 같은지 견준다. */

import { beforeEach, describe, expect, it, onTestFinished, vi } from 'vitest';
import { need, press, settled } from '../support/screen';
import type { Opened, Setup } from './support';
import { fixToday, good, monthData, openNew, openOld, stopAtToday } from './support';
import { watchDownloads } from './download-support';
import type { Log } from './download-support';
import { PEOPLE, day, expectSame, monthReply, person } from './table-support';

fixToday();

const BUTTON = '[data-settlement-ip-act="statements"]';
const LOOKS = ['font', 'fillStyle', 'strokeStyle', 'lineWidth', 'textAlign', 'textBaseline', 'globalAlpha'];
const CALLS = ['fillText', 'fillRect', 'beginPath', 'moveTo', 'arcTo', 'closePath', 'fill', 'stroke', 'scale'];

let drawn: Log = [];
/** 몇째 그림에서 파일을 못 만들지. 0 이면 모두 만든다. */
let failAt = 0;
let pictures = 0;

/** 그리는 부름을 그때의 글꼴 · 색과 함께 적는 붓. 글 너비는 글자 수와 크기로 정한다. */
function fakeContext(canvas: HTMLCanvasElement): object {
  const looks: Record<string, unknown> = { globalAlpha: 1 };
  const write = (name: string) => (...values: unknown[]): void => { drawn.push([name, ...values, ...LOOKS.map((look) => looks[look])]); };
  drawn.push(['그림판', canvas.width, canvas.height]);
  return Object.assign(looks, Object.fromEntries(CALLS.map((name) => [name, write(name)])), {
    measureText: (text: string) => ({ width: text.length * Number(/(\d+)px/.exec(String(looks.font))?.[1]) * 0.6 }),
  });
}

beforeEach(() => {
  failAt = 0;
  const context = vi.spyOn(HTMLCanvasElement.prototype, 'getContext').mockImplementation(function get(this: HTMLCanvasElement) { return fakeContext(this) as never; });
  const blob = vi.spyOn(HTMLCanvasElement.prototype, 'toBlob').mockImplementation(function toBlob(this: HTMLCanvasElement, done, type) {
    pictures += 1;
    drawn.push(['파일로', this.width, this.height, type]);
    done(pictures === failAt ? null : new Blob(['x'.repeat(pictures)], { type }));
  });
  onTestFinished(() => { context.mockRestore(); blob.mockRestore(); });
});

/** 명세서 단추를 누르고 다 내려받을 때까지 기다린 뒤 그림과 파일을 적는다. */
async function save(opened: Opened, meanwhile: () => Promise<unknown> | void = () => undefined): Promise<{ log: Log; drawn: Log }> {
  drawn = [];
  pictures = 0;
  const log = watchDownloads();
  const button = need<HTMLButtonElement>(opened.root, BUTTON);
  button.click();
  await meanwhile();
  await vi.waitFor(() => { expect(button.disabled).toBe(false); });
  await settled();
  return { log, drawn };
}

const month = (people: unknown, extra: object = {}, search = '') => (): Setup => ({ search, replies: monthReply({ people, ...extra }) });
const same = async (setup: () => Setup): Promise<{ log: Log; drawn: Log }> => (await expectSame(setup, (opened) => save(opened))).seen as { log: Log; drawn: Log };
const filesOf = ({ log }: { log: Log }): unknown[] => log.filter(([what]) => what === '내려받음').map(([, name]) => name);
const textsOf = (seen: { drawn: Log }): unknown[] => seen.drawn.filter(([what]) => what === 'fillText').map(([, text]) => text);

const LINE = { order_id: 71, item_name: '붙박이장', units: 7.5, unit_price: 40000, amount: 300000, checks: [], worker: '하늘' };
const MANUAL = { order_id: 72, item_name: '직접 넣은 장', units: 3, work: 90000, freight: 0 };
const LONG = '아주 긴 품목 이름이라서 한 줄에 다 들어가지 않고 여러 줄로 나뉘는 주방 상부장 하부장';

describe('그림', () => {
  it('지급 방식과 값이 저마다 다른 사람들', async () => {
    const seen = await same(month(PEOPLE));
    expect(filesOf(seen)).toHaveLength(PEOPLE.length);
    expect(seen.drawn.filter(([what]) => what === '파일로')).toHaveLength(PEOPLE.length);
  });

  it.each([
    ['세금 3.3%', { tax_type: 'WITHHOLD_3_3', tax: { tax_income: 9000, tax_local: 900 } }],
    ['세금계산서', { tax_type: 'VAT_10', tax: { vat: 32000 }, pay: 352000 }],
    ['세금 없음', { tax_type: 'NONE', tax: null }],
    ['지급 방식을 모름', { tax_type: null, tax: null, pay: null }],
    ['모르는 지급 방식', { tax_type: 'ODD' }],
    ['합계 0', { total: 0, pay: 0 }],
    ['합계가 음수', { total: -45000.4, pay: 0, adjustment: -345000 }],
    ['지난달 조정', { adjustment: 12000 }],
    ['반올림하면 0인 조정', { adjustment: 0.4 }],
    ['가불', { pay: 309440, pay_after_advance: 209440 }],
    ['가불이 더 많다', { pay: 100, pay_after_advance: -3000 }],
    ['가불 뒤가 더 크다', { pay: 100, pay_after_advance: 200 }],
    ['값이 비었다', { construction: null, freight: undefined, extras: 'x', total: null, pay: null, units_filled: null, days: undefined }],
    ['돈 드림', { paid: true, paid_at: '2026-12-04T16:30:00Z', closed_at: '2026-12-02T01:00:00Z' }],
    ['드린 날을 모른다', { paid: true, paid_at: null }],
  ])('%s', async (_name, extra) => {
    for (const closed of [true, false]) await same(month([person('하늘', extra)], { closed }));
  });

  it.each([
    ['단가가 있다', { lines: [LINE] }],
    ['단가가 0 이거나 없다', { lines: [{ ...LINE, unit_price: 0 }, { ...LINE, unit_price: null }, { ...LINE, units: 0 }, { ...LINE, units: 'x' }] }],
    ['사람이 고쳤다', { lines: [{ ...LINE, overridden: true }, { ...LINE, units_overridden: true }] }],
    ['확인할 것이 남았거나 금액이 없다', { lines: [{ ...LINE, checks: ['주소 없음'] }, { ...LINE, amount: null }, { ...LINE, amount: 0, checks: null }] }],
    ['품목과 주문이 없다', { lines: [{ ...LINE, item_name: '', order_id: null }, { ...LINE, order_id: 0 }] }],
    ['긴 이름과 띄어 쓰지 않은 이름', { lines: [{ ...LINE, item_name: LONG }, { ...LINE, item_name: LONG.replace(/ /g, '') }] }],
    ['AS 방문', { as_lines: [LINE, { ...LINE, absent: true }, { ...LINE, worker: '' }, { ...LINE, amount: null }, { ...LINE, amount: -5000 }] }],
    ['직접 넣은 줄', { manuals: [MANUAL, { ...MANUAL, freight: 30000, units: 0, item_name: null }, { ...MANUAL, work: -7000 }] }],
    ['채움과 운임과 추가', { fill: 20000, min_units: 5, far_km: 82, freight: 35000, extras: [{ order_id: 3, amount: -8000 }, { amount: 0 }, { amount: 1.5 }] }],
    ['아무것도 없다', { freight: 0 }],
    ['자수를 모른다', { lines: [LINE], units_filled: undefined, units: 2.25 }],
  ])('하루: %s', async (_name, extra) => {
    await same(month([person('하늘', { days: [day('2026-11-05', extra), day('2026-11-29', { lines: [LINE], freight: 0 })] })]));
  });

  it('재시공 줄은 적지 않는다', async () => {
    const seen = [];
    const days = [day('2026-11-05', { lines: [], remake_lines: [LINE] })];
    for (const open of [openOld, openNew]) {
      const opened = await open(month([person('하늘', { days })])());
      seen.push(await save(opened));
      opened.shell.remove();
    }
    expect(seen[1]).toEqual(seen[0]);
    expect(textsOf(seen[1] ?? { drawn: [['fillText', '붙박이장']] })).not.toContain('붙박이장');
  });

  it('줄이 아주 많으면 덜 키워 그린다', async () => {
    const days = Array.from({ length: 30 }, (_one, index) => day(`2026-11-${String(index + 1).padStart(2, '0')}`, { lines: Array(12).fill(LINE) }));
    const seen = await same(month([person('하늘', { days })]));
    expect(seen.drawn.filter(([what]) => what === '파일로')[0]?.[2]).toBe(32000);
  });

  it('금액이 정해지지 않은 줄은 적지 않고 세 배로 그린다', async () => {
    const seen = await same(month([person('하늘', { days: [day('2026-11-05', { freight: 0, lines: [LINE, { ...LINE, item_name: '빠질 장', amount: null }] })] })]));
    expect(textsOf(seen)).toContain('주문 71 · 7.5자 × 40,000원');
    expect(textsOf(seen)).not.toContain('빠질 장');
    expect(seen.drawn.filter(([what]) => what === '파일로')[0]?.[1]).toBe(1170);
  });
});

describe('파일', () => {
  it('이름에 쓸 수 없는 글자를 바꾸고 받은 차례대로 내려받는다', async () => {
    const seen = await same(month([person('나루'), person('가 / 람:*'), person('하늘')]));
    expect(filesOf(seen)).toEqual(['나루', '가_람_', '하늘'].map((name) => `시공비명세서_${name}_2026-11.png`));
    expect(seen.log.filter(([what, ms]) => what === '기다림' && ms === 400)).toHaveLength(2);
  });

  it.each([
    ['고른 사람만', '?ip_w=%EB%82%98%EB%A3%A8', 1],
    ['목록에 없는 사람은 고르지 않은 것과 같다', '?ip_w=zzz', 2],
    ['찾는 글은 따르지 않는다', '?ip_q=zzz', 2],
    ['확인 안 한 사람만 보아도 모두', '?ip_view=unchecked', 2],
    ['하루', '?ip_mode=day&ip_month=2026-11&ip_day=2026-11-05', 2],
  ])('%s', async (_name, search, count) => {
    expect(filesOf(await same(month([person('하늘', { checked: true }), person('나루')], {}, search)))).toHaveLength(count);
  });

  it('모두 끄면 모두 내려받는다', async () => {
    const { seen } = await expectSame(month([person('하늘'), person('나루')]), async (opened) => {
      for (const name of ['하늘', '나루']) await press(opened.root, `input[data-settlement-ip-worker-cb="${name}"]`);
      return save(opened);
    });
    expect(filesOf(seen as { log: Log })).toHaveLength(2);
  });

  it('그날 일한 사람이 없으면 알리기만 한다', async () => {
    for (const people of [[], null]) {
      const seen = await same(month(people, {}, '?ip_mode=day&ip_month=2026-11&ip_day=2026-11-05'));
      expect(seen).toEqual({ log: [['알림', '내려받을 기사님 명세서가 없습니다.']], drawn: [] });
    }
  });

  it('공통 알림이 없는 화면에서는 아래에 떴다 사라지는 칸으로 알린다', async () => {
    const noticeAfter = (opened: Opened): Promise<unknown> => {
      const box = (): HTMLElement | null => document.getElementById('foms-kv-copy-toast');
      vi.useFakeTimers({ toFake: ['setTimeout', 'clearTimeout'] });
      try {
        press(opened.root, BUTTON);
        const early = box()?.outerHTML;
        vi.advanceTimersByTime(2399);
        const late = box()?.className;
        vi.advanceTimersByTime(1);
        return Promise.resolve({ early, late, gone: box()?.className });
      } finally {
        box()?.remove();
        vi.useRealTimers();
        stopAtToday();   // 새 화면도 같은 날에 연다
      }
    };
    const { seen } = await expectSame(month([], {}, '?ip_mode=day&ip_month=2026-11&ip_day=2026-11-05'), noticeAfter);
    expect(seen).toEqual({
      early: '<div class="foms-inline-toast is-visible" id="foms-kv-copy-toast">내려받을 기사님 명세서가 없습니다.</div>',
      late: 'foms-inline-toast is-visible', gone: 'foms-inline-toast',
    });
  });

  it('그림을 못 만들면 거기서 멈추고 알린다', async () => {
    failAt = 2;
    const seen = await same(month([person('하늘'), person('나루'), person('가람')]));
    expect(filesOf(seen)).toHaveLength(1);
    expect(seen.log.slice(-1)).toEqual([['알림', '그림을 만들지 못했습니다.']]);
  });

  it('겹쳐 눌러도 한 번만 내려받고, 끝나면 다시 받을 수 있다', async () => {
    const { seen } = await expectSame(month([person('하늘'), person('나루')]), async (opened) => {
      const button = need<HTMLButtonElement>(opened.root, BUTTON);
      const first = await save(opened, () => {
        button.click();
        button.disabled = false;
        button.click();
      });
      return [first, await save(opened)];
    });
    for (const one of seen as { log: Log }[]) expect(filesOf(one)).toHaveLength(2);
  });

  it('내려받는 사이에 달을 바꾼다', async () => {
    await expectSame(month([person('하늘'), person('나루')]), async (opened) => {
      opened.server.on('GET /api/installer-pay/month', () => good(monthData({ month: '2026-12', people: [person('바다')] })));
      return save(opened, () => { need(opened.root, '[data-settlement-ip-quick="this"]').click(); });
    });
  });
});

describe('글꼴', () => {
  const useFonts = (load: () => Promise<unknown>): Log => {
    const asked: Log = [];
    Object.defineProperty(document, 'fonts', { configurable: true, value: { ready: Promise.resolve(), load: (...values: unknown[]) => { asked.push(values); return load(); } } });
    onTestFinished(() => { Reflect.deleteProperty(document, 'fonts'); });
    return asked;
  };
  it('글꼴을 받은 뒤에 그리고, 못 받아도 그린다', async () => {
    for (const load of [() => Promise.resolve([]), () => Promise.reject(new Error('못 받음'))]) {
      const { seen } = await expectSame(month([person('하늘')]), async (opened) => {
        opened.root.style.fontFamily = 'Test Sans';
        const asked = useFonts(load);
        return { asked, ...await save(opened) };
      });
      expect((seen as { asked: Log }).asked.map(([font]) => font)).toEqual([400, 700, 800].map((weight) => `${weight} 16px "Test Sans"`));
      expect(filesOf(seen as { log: Log })).toHaveLength(1);
    }
  });
});
