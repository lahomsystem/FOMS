/** 예전 주문서의 칸을 옛 스크립트와 새 코드로 똑같이 만져 보고, 남은 화면을 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import oldBody from '../../../templates/orders/partials/edit_order_body.html?raw';
import oldPage from '../../../templates/orders/edit_order.html?raw';

type Which = 'old' | 'new';
interface Setup { time?: string; before?: () => void; action?: string }
type Step = () => void;

const first = /<script>([\s\S]*?)<\/script>/.exec(oldPage)?.[1] ?? '';
/** 파일로 옮긴 앞 절반만 돌린다. 뒤 절반은 견적을 불러온다. */
const oldScript = `${first.split('// 계산기 탭: 매칭된 견적 로드')[0]}});`;
const form = /<form method="post"[\s\S]*?<\/form>/.exec(oldBody)?.[0] ?? '';

const q = <T extends Element = HTMLInputElement>(id: string): T => {
  const found = document.querySelector<T>(`#${id}`);
  if (!found) throw new Error(`없는 요소: ${id}`);
  return found;
};
const type = (id: string, value: string, event = 'input'): void => {
  q(id).value = value;
  q(id).dispatchEvent(new Event(event, { bubbles: true }));
};
const pick = (id: string, value: string): void => type(id, value, 'change');
const check = (id: string, on: boolean): void => {
  q(id).checked = on;
  q(id).dispatchEvent(new Event('change', { bubbles: true }));
};
const click = (id: string): void => { q(id).dispatchEvent(new MouseEvent('click', { bubbles: true })); };
const send = (): void => { q('editOrderForm').dispatchEvent(new Event('submit', { bubbles: true, cancelable: true })); };

function draw({ time = '', action = '/edit/1' }: Setup): void {
  const plain = form.replace(/\{\{ url_for\('order_edit[\s\S]*?\}\}/, action).replace(/\{#[\s\S]*?#\}|\{%[\s\S]*?%\}|\{\{[\s\S]*?\}\}/g, '');
  document.head.innerHTML = '<style>.d-none { display: none !important }</style>';
  document.body.innerHTML = `${plain}<div id="edit-order-page" data-measurement-time="${time}"></div>`;
}

async function turnOn(which: Which, time: string): Promise<void> {
  const ready: EventListener[] = [];
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((name: string, listener: EventListenerOrEventListenerObject) => {
    if (name === 'DOMContentLoaded' && typeof listener === 'function') ready.push(listener);
  });
  if (which === 'old') {
    new Function(oldScript.replace('{{ order.measurement_time }}', time))();
  } else {
    vi.resetModules();
    const { startPlainOrder } = await import('../../../frontend/order_edit/page/plain-order');
    ready.length = 0;
    startPlainOrder();
  }
  spy.mockRestore();
  expect(ready).toHaveLength(1);
  ready.forEach((run) => run(new Event('DOMContentLoaded')));
}

/** 켜자마자와 할 일마다, 칸의 값과 태그를 모두 적는다. */
async function record(which: Which, setup: Setup, steps: Step[]): Promise<string[]> {
  draw(setup);
  setup.before?.();
  const height = vi.spyOn(HTMLElement.prototype, 'scrollHeight', 'get').mockImplementation(function (this: HTMLElement) {
    return 20 + (this as HTMLTextAreaElement).value.length;
  });
  const look = (): string => JSON.stringify([
    document.body.innerHTML,
    [...document.querySelectorAll<HTMLInputElement>('input, select, textarea')].map((one) => [one.id, one.name, one.value, one.checked]),
  ]);
  await turnOn(which, setup.time ?? '');
  const seen = [look()];
  for (const step of steps) {
    step();
    seen.push(look());
  }
  height.mockRestore();
  return seen;
}

async function same(setup: Setup, steps: Step[]): Promise<string[]> {
  const old = await record('old', setup, steps);
  expect(await record('new', setup, steps)).toEqual(old);
  return old;
}

afterEach(() => { vi.restoreAllMocks(); });

const TEXT = '고객명 : 홍길동\n연락처:010\n주 소 :서울\n실측일: \n시 간 : \n시공일 :상담\n고객명: 둘째\n메모';
const withText = (text = TEXT) => (): void => { q('options_online').value = text; };

describe('옵션 적는 방식', () => {
  it.each(['online', 'direct'])('%s 로 열고 바꾼다', async (way) => {
    const seen = await same({ before: () => { withText()(); q('option_type').value = way; q('notes').value = '비고'; } }, [
      () => pick('option_type', 'direct'),
      () => { q('direct_quote').value = '긴 견적'; q('direct_color').value = '흰색'; },
      () => pick('option_type', 'online'),
      () => { q('direct_color').value = '검정'; },
      () => click('restore_direct_options_btn'),
    ]);
    expect(seen[seen.length - 1]).toContain('"direct_color","direct_color","흰색"');
  });

  it.each([true, false])('모두 삭제를 묻고 되돌린다(%s)', async (yes) => {
    const ask = vi.fn(() => yes);
    vi.stubGlobal('confirm', ask);
    await same({ before: () => { q('direct_quote').value = '견적'; q('direct_misc').value = '기타'; } }, [
      () => click('restore_direct_options_btn'),
      () => click('clear_direct_options_btn'),
      () => click('restore_direct_options_btn'),
    ]);
    expect(ask.mock.calls).toEqual([['직접 입력된 모든 옵션 내용을 지우시겠습니까?'], ['직접 입력된 모든 옵션 내용을 지우시겠습니까?']]);
    vi.unstubAllGlobals();
  });
});

it('결제금액에 쉼표를 찍는다', async () => {
  await same({}, ['1234567', '0012', '가1나2,345원', '원', '', '0'].map((value) => () => type('payment_amount', value)));
});

describe('실측시간', () => {
  it.each(['종일', '오전', '오후', '14:30', '', 'None'])('저장된 값이 "%s" 일 때', async (time) => {
    const before = (): void => { withText()(); q('measurement_time').value = time.includes(':') ? time : ''; };
    for (const action of ['/edit/1', '/edit/1?from=edit_order']) {
      await same({ time, before, action }, [
        send,
        () => pick('measurement_time_select', 'time_input'),
        () => type('measurement_time', '09:05'),
        send,
        () => pick('measurement_time_select', '오후'),
        send,
        () => pick('measurement_time_select', '종일'),
        send,
        () => pick('measurement_time_select', 'time_input'),
        send,
      ]);
    }
  });
});

describe('지방 주문', () => {
  it.each(['', '하우드 시공', '협력사 시공'])('시공 구분이 "%s" 일 때', async (kind) => {
    const before = (): void => {
      q('is_regional').checked = kind !== '';
      q('construction_type').value = kind;
      if (kind === '하우드 시공') q('cargo-sent-div').classList.add('d-none');
    };
    const boxes = ['measurement_completed', 'regional_sales_order_upload', 'regional_blueprint_sent', 'regional_order_upload', 'regional_cargo_sent'];
    await same({ before }, [
      ...boxes.map((id) => () => check(id, true)),
      () => pick('construction_type', '협력사 시공'),
      () => check('regional_construction_info_sent', true),
      () => pick('construction_type', '하우드 시공'),
      () => check('measurement_completed', false),
      () => check('is_regional', kind === ''),
      () => check('is_regional', kind !== ''),
    ]);
  });
});

describe('온라인 옵션 글', () => {
  it.each([TEXT, '', '고객명 없음\n 고객명: 앞칸\n시간:1:2\n주소 : 옛 주소', '연락처 : 1\r\n시공일:'])('칸을 고치면 맞춘다 %#', async (text) => {
    await same({ before: withText(text) }, [
      () => type('customer_name', '김철수'),
      () => type('phone', '010-0000-0000'),
      () => type('address', '  서울 1 \n둘째 줄'),
      () => type('address', ''),
      () => type('measurement_date', '2026-01-05'),
      () => type('measurement_date', ''),
      () => type('scheduled_date', '2026-02-03'),
      () => type('completion_date', '2026-12-31'),
      () => type('completion_date', ''),
      () => type('scheduled_date', ''),
    ]);
  });
});

it('다른 화면에 끼운 주문서에서는 아무것도 하지 않는다', async () => {
  draw({});
  q<HTMLElement>('edit-order-page').remove();
  vi.resetModules();
  const { startPlainOrder } = await import('../../../frontend/order_edit/page/plain-order');
  const listen = vi.spyOn(document, 'addEventListener');
  startPlainOrder();
  expect(listen).not.toHaveBeenCalled();
});

it('옛 스크립트가 내놓던 escapeHtml 과 같은 글을 낸다', async () => {
  const old = new Function(`${oldScript}; return escapeHtml;`)() as (text: unknown) => string;
  Reflect.deleteProperty(window, 'escapeHtml');
  vi.resetModules();
  const { escapeHtml } = await import('../../../frontend/order_edit/shared/words');
  for (const text of ['', '<b>"홍길동" & \'김철수\'</b>', '0', 'a\n b']) expect(escapeHtml(text)).toBe(old(text));
});
