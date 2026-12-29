/** 주문 표의 기능을 옛 스크립트와 새 코드로 똑같이 눌러 보고, 남은 화면을 견준다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import oldPage from '../../../templates/orders/index.html?raw';

type Which = 'old' | 'new';
type Step = (keep: (name: string) => void) => void;
type Listening = [string, EventListenerOrEventListenerObject];

const BOUND = '__FOMS_ORDERS_INDEX_BOUND';
const oldScript = /<script>([\s\S]*?)<\/script>/.exec(oldPage)?.[1] ?? '';

const longCell = (kind: 'options' | 'notes', icon: string, full = true): string => `<td class="${kind}-cell">
  <span class="${kind}-summary">줄인 글</span>
  <button type="button" class="toggle-${kind}" aria-expanded="false"><i class="fas ${icon}"></i></button>
  ${full ? `<div class="${kind}-full-content" style="display: none">긴 글</div>` : ''}</td>`;
const row = (id: number, phone: string, extra = ''): string => `<tr id="row-${id}">
  <td><input type="checkbox" class="order-checkbox" name="selected_order" value="${id}" ${extra}></td>
  <td class="th-id">${id}</td><td class="customer-name-cell">홍길동 <span class="badge">새것</span><b>님</b></td>
  <td class="th-phone"> ${phone} </td><td class="plain"><a href="#x">보기</a> <input type="checkbox" class="other"></td>
  ${longCell('options', 'fa-plus')}${longCell('notes', 'fa-chevron-down')}</tr>`;
const PHONES = ['', '없음', '1234567', '12345678', '021234567', '0212345678', '0311234567', '0504123456', '01012345678',
  '010-1234-5678', '050412345678', '0101234567890'];
const table = (rows: string): string => `<form id="main-filter-form" data-current-status="RECEIVED" data-current-region="서울"></form>
  <select id="bulk-action" name="action" form="bulk-action-form"><option value=""></option>
    ${['change_status', 'change_measurement_date', 'change_manager', 'copy', 'delete'].map((name) => `<option value="${name}">${name}</option>`).join('')}
  </select>
  <select id="status-select" class="d-none"><option value=""></option><option value="DONE">완료</option></select>
  <input type="date" id="measurement-date-input" class="d-none"><input id="manager-name-input" class="d-none">
  <form id="bulk-action-form">
  <div class="table-fixed-header"><table><thead><tr><th><input type="checkbox" id="select-all"></th>
    <th class="th-id" style="min-width: 60px"><div>번호</div><div class="resize-handle"></div></th>
    <th class="th-customer-name">고객명<div class="resize-handle"></div></th>
    <th class="free"><button type="button" id="toggle-all-options"><i class="fas fa-plus"></i></button><div class="resize-handle"></div></th>
    <th><button type="button" id="toggle-all-notes"><i class="fas fa-chevron-down"></i></button></th></tr>
    <tr><th><input class="column-filter" name="filter_id"></th><th><select class="column-filter" name="filter_status">
      <option value=""></option><option value="A">가</option></select></th></tr></thead>
    <tbody>${rows}</tbody></table></div>
  <button type="button" id="apply-column-filters-btn">거르기</button></form>`;
const THREE = table(row(1, '01012345678') + row(2, '0212345678') + row(3, '0504123456'));

const q = <T extends Element = HTMLElement>(selector: string): T => {
  const found = document.querySelector<T>(selector);
  if (!found) throw new Error(`없는 요소: ${selector}`);
  return found;
};
const click = (selector: string): void => { q(selector).dispatchEvent(new MouseEvent('click', { bubbles: true, cancelable: true })); };
const mouse = (target: EventTarget, type: string, pageX: number): void => {
  const event = new MouseEvent(type, { bubbles: true, cancelable: true });
  Object.defineProperty(event, 'pageX', { value: pageX });
  target.dispatchEvent(event);
};

/** 열린 화면에서 코드를 처음부터 다시 돌린다. 셸이 화면을 갈아 끼울 때와 같다. */
async function start(which: Which): Promise<void> {
  if (which === 'old') {
    new Function(oldScript)();
    return;
  }
  vi.resetModules();
  (await import('../../../frontend/order_list/page/tools')).startListTools();
}

/** 화면을 차례로 열며 할 일을 하고, 그때마다 태그 · 고른 네모 · 띄운 말을 적는다. */
async function record(which: Which, screens: Array<[string, Step]>): Promise<unknown[]> {
  const seen: unknown[] = [];
  const listening: Listening[] = [];
  const add = document.addEventListener.bind(document);
  const spy = vi.spyOn(document, 'addEventListener').mockImplementation((type: string, listener: EventListenerOrEventListenerObject) => {
    listening.push([type, listener]);
    add(type, listener);
  });
  vi.stubGlobal('alert', (text: string) => { seen.push(['알림', text]); });
  vi.spyOn(HTMLFormElement.prototype, 'submit').mockImplementation(function submit(this: HTMLFormElement) {
    seen.push(['보냄', this.id, this.innerHTML]);
  });
  vi.spyOn(HTMLElement.prototype, 'offsetWidth', 'get').mockImplementation(function width(this: HTMLElement) {
    return this.tagName === 'TH' ? 100 : (this.textContent ?? '').length * 7;
  });
  const watch = (event: Event): void => { seen.push([event.type, event.defaultPrevented]); };
  document.body.addEventListener('mousedown', watch);
  window.addEventListener('click', watch);
  for (const [html, step] of screens) {
    document.body.innerHTML = html;
    await start(which);
    const keep = (name: string): void => {
      const boxes = Array.from(document.querySelectorAll<HTMLInputElement>('input[type="checkbox"]'), (box) => [box.checked, box.indeterminate]);
      seen.push([name, document.body.className, document.body.innerHTML, boxes]);
    };
    keep('처음');
    step(keep);
  }
  document.body.removeEventListener('mousedown', watch);
  window.removeEventListener('click', watch);
  spy.mockRestore();
  listening.forEach(([type, listener]) => document.removeEventListener(type, listener));
  seen.push(['문서 듣기', listening.map(([type]) => type).filter((type) => type !== 'click').sort()]);
  return seen;
}

function clean(): void {
  document.body.innerHTML = '';
  document.body.className = '';
  Reflect.deleteProperty(window, BOUND);
  Reflect.deleteProperty(window, 'fomsHub');
}

async function same(...screens: Array<[string, Step]>): Promise<unknown[]> {
  clean();
  const before = await record('old', screens);
  clean();
  const after = await record('new', screens);
  expect(before.length).toBeGreaterThan(1);
  expect(after).toEqual(before);
  return before;
}

afterEach(() => {
  clean();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

describe('옛 스크립트와 똑같다', () => {
  it('전화번호에 줄표를 넣고 고른 줄을 칠한다', async () => {
    const seen = await same([table(PHONES.map((phone, at) => row(at, phone, at === 2 ? 'checked' : '')).join('')), () => undefined]);
    for (const phone of ['02-1234-5678', '031-123-4567', '0504-123-456', '010-1234-5678', '0504-1234-5678', '1234-5678']) {
      expect(JSON.stringify(seen)).toContain(phone);
    }
  });

  it('줄 · 네모 · 맨 위 네모로 고른다', async () => {
    await same([THREE, (keep) => {
      for (const spot of ['#row-1 .plain', '#row-2 .plain', '#row-3 .plain', '#row-1 .plain', '#row-2 a', '#row-2 .other',
        '#row-3 .order-checkbox', '#row-2 .order-checkbox', '#select-all', '#select-all', '#row-1 .toggle-notes i', '#row-1 .badge']) {
        click(spot);
        keep(spot);
      }
    }]);
  });

  it('줄이 없거나 표에 네모가 없어도 멈추지 않는다', async () => {
    await same([table(''), (keep) => { click('#select-all'); click('#toggle-all-options'); click('#toggle-all-notes'); keep('누름'); }],
      ['<div class="table-fixed-header"><table><thead><tr><th>글</th></tr></thead><tbody><tr><td class="only">글</td></tr></tbody></table></div>', (keep) => { click('.only'); keep('누름'); }]);
  });

  it.each([true, false])('한꺼번에 바꾸기: 빠진 것을 알리고, 휴지통은 물어본다(답 %s)', async (answer) => {
    const asked: string[] = [];
    vi.stubGlobal('confirm', (text: string) => { asked.push(text); return answer; });
    await same([THREE, (keep) => {
      const action = q<HTMLSelectElement>('#bulk-action');
      const send = (name: string): void => {
        const event = new Event('submit', { bubbles: true, cancelable: true });
        q('#bulk-action-form').dispatchEvent(event);
        keep(`${name} 막힘 ${event.defaultPrevented}`);
      };
      const choose = (value: string): void => { action.value = value; action.dispatchEvent(new Event('change', { bubbles: true })); };
      send('고른 것 없음');
      click('#row-1 .plain');
      send('작업 없음');
      for (const value of ['change_status', 'change_measurement_date', 'change_manager', 'copy', 'delete', '']) {
        choose(value);
        send(value);
      }
      q<HTMLInputElement>('#manager-name-input').value = '   ';
      choose('change_manager');
      send('빈칸만 적음');
      q<HTMLInputElement>('#manager-name-input').value = '김철수';
      send('담당자 적음');
      q<HTMLSelectElement>('#status-select').value = 'DONE';
      choose('change_status');
      send('상태 고름');
      q<HTMLInputElement>('#measurement-date-input').value = '2030-01-02';
      choose('change_measurement_date');
      send('실측일 고름');
    }]);
    expect(asked).toEqual(Array(2).fill('선택한 주문을 휴지통으로 이동하시겠습니까?'));
  });

  it('열마다 거르기: 적은 것만 실어 보내고 Enter 로도 보낸다', async () => {
    const seen = await same([THREE, () => {
      const filter = q<HTMLInputElement>('input.column-filter');
      const key = (name: string): boolean => filter.dispatchEvent(new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true }));
      filter.value = '12';
      expect([key('a'), key('Enter')]).toEqual([true, false]);
      q<HTMLSelectElement>('select.column-filter').value = 'A';
      delete q('#main-filter-form').dataset.currentStatus;
      delete q('#main-filter-form').dataset.currentRegion;
      click('#apply-column-filters-btn');
      q('#main-filter-form').remove();
      click('#apply-column-filters-btn');
    }]);
    expect(seen.filter((one) => Array.isArray(one) && one[0] === '보냄')).toHaveLength(2);
  });

  it('긴 글을 하나씩, 또 한꺼번에 펼치고 접는다', async () => {
    const some = table(row(1, '') + row(2, '') + `<tr>${longCell('options', 'fa-plus', false)}<td class="notes-cell">단추 없음</td></tr>`);
    for (const html of [THREE, some]) {
      await same([html, (keep) => {
        for (const spot of ['#row-1 .toggle-options i', '#row-1 .toggle-notes', '#toggle-all-options', '#toggle-all-notes',
          '#row-2 .toggle-options', '#row-2 .toggle-notes', '#row-2 .toggle-options', '#row-2 .toggle-notes i',
          '#toggle-all-options', '#toggle-all-notes', '#toggle-all-notes', '#row-2 .options-summary']) {
          click(spot);
          keep(spot);
        }
      }]);
    }
  });

  it('열 너비를 글에 맞추고 손잡이로 바꾼다', async () => {
    const seen = await same([THREE, (keep) => {
      for (const head of ['th.th-id', 'th.th-customer-name', 'th.free']) {
        mouse(q(`${head} .resize-handle`), 'mousedown', 200);
        keep('잡음');
        for (const x of [260, 161, 160, 159, 151, 150, 20, 230]) {
          mouse(document, 'mousemove', x);
          keep(`끎 ${x}`);
        }
        mouse(document, 'mouseup', 230);
        mouse(document, 'mousemove', 400);
        keep('놓음');
      }
    }]);
    expect(JSON.stringify(seen)).toContain('width: 160px');
  });
});

describe('화면을 갈아 끼워도 옛 스크립트와 똑같다', () => {
  it('문서에 거는 듣기는 한 번만 걸려, 다시 연 화면에서도 한 번씩만 움직인다', async () => {
    const press: Step = (keep) => {
      for (const spot of ['#row-1 .toggle-options', '#row-1 .toggle-notes', '#row-2 .order-checkbox', '#row-3 .plain', '#toggle-all-notes']) {
        click(spot);
        keep(spot);
      }
    };
    const seen = await same([THREE, press], [THREE, press], [THREE, press]);
    expect(seen.slice(-1)[0]).toEqual(['문서 듣기', ['change']]);
  });

  it('열을 끄는 도중에 화면이 바뀌어도 놓으면 끝난다', async () => {
    await same([THREE, () => { mouse(q('th.th-id .resize-handle'), 'mousedown', 100); }], [THREE, (keep) => {
      mouse(document, 'mousemove', 300);
      keep('옮긴 뒤 끎');
      mouse(document, 'mouseup', 300);
      keep('놓음');
    }]);
  });

  it.each<[Which, Which]>([['old', 'new'], ['new', 'old']])('%s 화면을 보던 탭에 %s 화면이 들어와도 두 번 걸리지 않는다', async (first, second) => {
    clean();
    const add = vi.spyOn(document, 'addEventListener');
    document.body.innerHTML = THREE;
    await start(first);
    const once = add.mock.calls.length;
    expect(once).toBeGreaterThan(0);
    document.body.innerHTML = THREE;
    await start(second);
    expect(add.mock.calls).toHaveLength(once);
    click('#row-1 .toggle-options');
    expect(q('#row-1 .options-cell').classList.contains('expanded')).toBe(true);
    add.mock.calls.forEach(([type, listener]) => document.removeEventListener(type, listener));
  });
});
