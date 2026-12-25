/** 주소 찾기 · 구획 이동 · 연락처 칸이 옛 스크립트와 똑같이 도는지 본다. */
import { afterEach, describe, expect, it, vi } from 'vitest';
import { nextTurn } from '../support/turn';
import { asked, reset } from './old-shared';
import { type Desk, el, press, same, server, tell } from './e3-7-both';

afterEach(() => {
  vi.useRealTimers();
  reset();
});

describe('주소 찾기', () => {
  const page = `<input id="erp-address" value="서울 송파구"><button id="erp-address-search-btn"></button><div id="erpAddressSearchModal">
    <input id="erp-address-modal-query"><button id="erp-address-modal-search-btn"></button><input id="erp-address-modal-detail" value="지난 것">
    <div id="erp-address-modal-status"></div><div id="erp-address-modal-results"></div><button id="erp-address-modal-apply-btn"></button></div>`;
  const FOUND = { success: true, results: [
    { road_address_name: '송파대로 345', building_name: '<헬리오>', region_3depth_name: '가락동' },
    { address_name: '가락동 1' }, { region_3depth_name: '문정동' }, { building_name: '빌딩' }] };
  const search = (...answers: unknown[]) => async ({ api, shot }: Desk) => {
    server(...answers);
    api.bindAddressSearch();
    press('#erp-address-search-btn');
    shot();
    await vi.advanceTimersByTimeAsync(200);
    shot();
    press('#erp-address-modal-search-btn');
    shot();
    await nextTurn();
    shot();
  };
  const choose = (nth: number) => press(`#erp-address-modal-results button:nth-child(${nth})`);
  it('찾은 주소를 고르고 상세주소와 함께 넣는다', async () => {
    const { text, shots } = await same(page, async (desk) => {
      await search(FOUND)(desk);
      choose(2);
      choose(1);
      desk.shot();
      el('#erp-address-modal-detail').value = ' 101동 ';
      press('#erp-address-modal-apply-btn');
    });
    expect(text).toContain('/api/address/search?q=%EC%84%9C%EC%9A%B8+%EC%86%A1%ED%8C%8C%EA%B5%AC&size=10');
    expect(text).toContain('4건 검색됨');
    expect(shots[1]).toMatchObject({ focused: 'erp-address-modal-query' });
    expect(JSON.stringify(shots.slice(-1)[0])).toContain('송파대로 345, <헬리오> 101동');
  });
  it('창을 닫거나 다시 찾으면 고른 것을 잊는다', async () => {
    for (const forget of [() => tell('#erpAddressSearchModal', 'hidden.bs.modal'), () => press('#erp-address-search-btn'), () => press('#erp-address-modal-search-btn')]) {
      const { shots } = await same(page, async (desk) => {
        await search(FOUND)(desk);
        choose(1);
        forget();
        el('#erp-address-modal-detail').value = '102동';
        press('#erp-address-modal-apply-btn');
      });
      expect(shots.slice(-1)[0]).toMatchObject({ cells: [['erp-address', '102동', false], expect.anything(), expect.anything()] });
    }
  });
  it('엔터로도 찾고, 빈칸이면 찾지 않는다', async () => {
    const key = (name: string, value: string) => same(page, async ({ api }) => {
      server({ success: true, results: null });
      api.bindAddressSearch();
      el('#erp-address-modal-query').value = value;
      const event = new KeyboardEvent('keydown', { key: name, bubbles: true, cancelable: true });
      el('#erp-address-modal-query').dispatchEvent(event);
      return event.defaultPrevented;
    });
    const found = await key('Enter', ' 문정동 ');
    expect(found.result).toBe(true);
    expect(found.text).toContain('0건 검색됨');
    expect((await key('Enter', '  ')).text).not.toContain('/api/address');
    expect((await key('a', '문정동')).text).not.toContain('/api/address');
  });
  it('못 찾으면 까닭을 보여 준다', async () => {
    expect((await same(page, search({ success: false, message: '잠시 뒤에' }))).text).toContain('잠시 뒤에');
    expect((await same(page, search({ success: false }))).text).toContain('검색 실패');
    expect((await same(page, search(new Error('끊김')))).text).toContain('검색 실패: 끊김');
  });
  it('창이나 칸이 없는 화면에서도 터지지 않는다', async () => {
    const bind = ({ api }: Desk) => { api.bindAddressSearch(); };
    await same('', bind);
    await same(page.replace('id="erpAddressSearchModal"', ''), async ({ api }) => {
      server(FOUND);
      api.bindAddressSearch();
      press('#erp-address-search-btn');
      press('#erp-address-modal-apply-btn');
    });
    for (const id of ['erp-address', 'erp-address-modal-query', 'erp-address-modal-detail', 'erp-address-modal-status']) {
      await same(page.replace(`id="${id}"`, ''), async (desk) => { await search(FOUND)(desk); press('#erp-address-modal-apply-btn'); });
    }
  });
  it('찾는 사이 화면을 옮기면 새 창은 그대로 두고, 새 창에서 다시 찾는다', async () => {
    const { text } = await same(page, async (desk) => {
      server(FOUND);
      desk.api.bindAddressSearch();
      press('#erp-address-search-btn');
      press('#erp-address-modal-search-btn');
      const api = await desk.go(page);
      await nextTurn();
      desk.shot();
      await search(FOUND)({ ...desk, api });
      choose(2);
      press('#erp-address-modal-apply-btn');
    });
    expect(text).toContain('가락동 1');
  });
});

describe('구획 이동', () => {
  const page = `<div class="erp-order-mobile-form"><nav id="erp-mobile-secnav">${['open', 'shut', 'lone', 'gone'].map((one) => `<button class="erp-mobile-secnav-chip" id="to-${one}" data-erp-secnav-target="${one}"><i></i></button>`).join('')}<b id="gap"></b></nav>
    <section id="open"><button class="erp-mobile-collapse-toggle" aria-expanded="true"></button></section>
    <section id="shut"><button class="erp-mobile-collapse-toggle" aria-expanded="false" data-bs-target="#body"></button><div id="body"></div></section>
    <section id="lone"><button class="erp-mobile-collapse-toggle" aria-expanded="false"></button></section></div>`;
  const place = (height: number, zoom?: number) => {
    window.scrollTo = ((to: unknown) => { asked.push(['옮김', to]); }) as typeof window.scrollTo;
    if (zoom) Reflect.set(window, 'fomsUiZoom', () => zoom);
    Object.defineProperty(document, 'scrollingElement', { configurable: true, value: { scrollHeight: height } });
    vi.spyOn(Element.prototype, 'getBoundingClientRect').mockImplementation(function rect(this: Element) {
      return { top: this.id === 'shut' ? 900 : 700, height: this.id === 'erp-mobile-secnav' ? 40 : 100 } as DOMRect;
    });
    el('#erp-mobile-secnav').style.top = '12px';
    for (const button of document.querySelectorAll('.erp-mobile-collapse-toggle')) button.addEventListener('click', () => { asked.push(['펼침', button.parentElement?.id]); });
  };
  const jump = (height: number, zoom: number | undefined, ...presses: string[]) => async ({ api, shot }: Desk) => {
    place(height, zoom);
    api.initErpMobileSecNav();
    api.initErpMobileSecNav();
    for (const selector of presses) { press(selector); shot(); }
    tell('#body', 'shown.bs.collapse');
    await vi.runAllTimersAsync();
    tell('#body', 'shown.bs.collapse');
  };
  it('단추 줄 바로 아래로 옮기고, 모자라면 아래에 빈 자리를 만든다', async () => {
    const { text } = await same(page, jump(5000, undefined, '#to-open i'));
    expect(text).toContain('["옮김",{"top":640,"behavior":"auto"}]');
    expect(text).not.toContain('secnav-tail');
    expect((await same(page, jump(800, undefined, '#to-open'))).text).toContain('--erp-mobile-secnav-tail');
    await same(page, jump(800, 0.8, '#to-open', '#to-open'));
  });
  it('접힌 구획은 펴진 뒤에 옮기고 마지막에 누른 것만 따른다', async () => {
    const { text } = await same(page, jump(5000, undefined, '#to-shut'));
    expect(text).toContain('["펼침","shut"],["옮김",{"top":840');
    expect((await same(page, jump(5000, undefined, '#to-lone'))).text).toContain('["펼침","lone"],["옮김"');
    expect((await same(page, jump(5000, undefined, '#to-shut', '#to-open'))).text.match(/"top":840/g)).toBeNull();
    const late = await same(page, async (desk) => {
      place(800);
      desk.api.initErpMobileSecNav();
      press('#to-shut');
      press('#to-open');
      await vi.runAllTimersAsync();
      tell('#body', 'shown.bs.collapse');
    });
    expect(JSON.stringify(late.shots.slice(-1))).toContain('--erp-mobile-secnav-tail');
    for (const nothing of ['#to-gone', '#gap']) expect((await same(page, jump(5000, undefined, nothing))).text).not.toContain('옮김');
  });
  it('폰 화면이 아니면 옮기지 않고, 화면을 갈아 끼우면 새 단추 줄에 다시 건다', async () => {
    expect((await same(page.replace('erp-order-mobile-form', ''), jump(5000, undefined, '#to-open'))).text).not.toContain('옮김');
    await same('', ({ api }) => { api.initErpMobileSecNav(); });
    const { text } = await same(page, async (desk) => {
      await jump(5000, undefined, '#to-open')(desk);
      const api = await desk.go(page);
      await jump(5000, undefined, '#to-shut')({ ...desk, api });
    });
    expect(text).toContain('"top":840');
  });
});

describe('연락처 칸', () => {
  const page = '<input type="checkbox" id="erp-manual-phone-input"><textarea id="erp-customer-phone"></textarea>';
  const typed = (value: string, kind: string, byHand = false) => ({ api }: Desk) => {
    api.bindPhoneFormat();
    el('#erp-manual-phone-input').checked = byHand;
    el('#erp-customer-phone').value = value;
    tell(kind === 'toggle' ? '#erp-manual-phone-input' : '#erp-customer-phone', kind === 'toggle' ? 'change' : kind);
    return el('#erp-customer-phone').value;
  };
  it('적을 때와 떠날 때, 직접 입력을 끌 때 하이픈을 넣는다', async () => {
    for (const kind of ['input', 'blur', 'change', 'toggle']) {
      expect((await same(page, typed('01000001234', kind))).result).toBe('010-0000-1234');
      expect((await same(page, typed('01000001234', kind, true))).result).toBe('01000001234');
    }
    expect((await same(page, typed('02\n12345678', 'input'))).result).toBe('02\n12345678');
  });
  it('칸이 없거나 화면을 갈아 끼워도 똑같다', async () => {
    const bind = ({ api }: Desk) => { api.bindPhoneFormat(); };
    await same('', bind);
    await same('<input type="checkbox" id="erp-manual-phone-input">', bind);
    await same('<input id="erp-customer-phone">', ({ api }) => { api.bindPhoneFormat(); el('#erp-customer-phone').value = '0212345678'; tell('#erp-customer-phone', 'input'); });
    const { result } = await same(page, async (desk) => {
      typed('01000001234', 'input')(desk);
      const api = await desk.go(page);
      return typed('01000005678', 'input')({ ...desk, api });
    });
    expect(result).toBe('010-0000-5678');
  });
});
